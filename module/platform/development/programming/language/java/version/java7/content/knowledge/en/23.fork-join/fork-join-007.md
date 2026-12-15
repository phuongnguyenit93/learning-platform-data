# Executing Multiple Tasks with invokeAll in Java Fork/Join

**Topic:** Java 7 — Fork/Join  
**Lesson:** Executing Multiple Tasks with `invokeAll`  
**Practical Version:** Java 17+; `java.util.concurrent.ForkJoinTask`, `RecursiveTask`, `RecursiveAction`, `ForkJoinPool`, and `ExecutorService` remain currently supported Java APIs. This lesson uses only applicable knowledge, avoiding deprecated/legacy APIs.

## 1. The Problem invokeAll Solves

Imagine you need to sum a very large array. One task could sum the whole array itself; however, if multiple CPU cores are available and the two array halves are independent, you can:

1. Split the array into two ranges `[lo, mid)` and `[mid, hi)`.
2. Create two separate `RecursiveTask<Long>` instances.
3. **Launch both tasks and await their completion** with `ForkJoinTask.invokeAll(left, right)`.
4. Read both results via `left.join()` and `right.join()`.
5. Combine the two partial sums according to the computation contract.

```text
                      Root SumTask
                      [0, 16)
                      /     \
                    /         \
          Left [0, 8)        Right [8, 16)
             /   \               /    \
        [0,4)   [4,8)       [8,12)   [12,16)
          |        |            |          |
        leaf      leaf         leaf       leaf
          \        /            \          /
          invokeAll              invokeAll
             \                      /
               combine results
                      |
                    136
```

`ForkJoinTask.invokeAll` is a **utility to fork/join a group of tasks**, suitable when branches can run independently and the next step **needs the results of all of them**.

**Key point:** `invokeAll` **does not mean each task owns a thread**, **does not guarantee execution order**, and **does not automatically combine return values**. It manages execution and awaits completion; you still write the `compute` and `combine` logic.

Inside a `RecursiveTask`, there are usually two valid choices:

```java
// Approach 1: written manually when there are only two branches.
left.fork();
Result rightValue = right.compute();
Result leftValue = left.join();
return combine(leftValue, rightValue);

// Approach 2: invokeAll utility.
ForkJoinTask.invokeAll(left, right);
return combine(left.join(), right.join());
```

This is an **illustrative snippet**, where `Result`, `left`, `right`, and `combine` are defined by the application. Both styles express the same computational logic, differing in expressiveness and scheduling details. Do not force Approach 2 for every branch, and do not claim one is faster without benchmarking.

### 1.1. When Should It Be Used?

- There are **two or more** independent branches of work.
- Branches have clear **stopping conditions**; work volume is large enough for parallelism to pay off.
- Once all branches finish, the parent will **read results or merge data**.
- Input data is not mutated unexpectedly, or each branch **owns a disjoint write range**.
- Dependencies form an acyclic DAG, with no child waiting back on its parent.
- Tasks are primarily CPU-bound; avoid long I/O/blocking inside the pool merely because an API mentions "parallel."

Suitable examples: summing, counting, min/max, merge sort, analyzing independent segments, processing non-overlapping image tiles, or analyzing subtrees.

It is unnecessary when there are only a few values, or when most time is spent in network/database latency; splitting into thousands of tiny tasks usually just adds overhead.

## 2. Distinguishing **Two Families of invokeAll** in Java

This is where learners make mistakes most often.

| API | Accepts | Returns | Meaning |
| --- | --- | --- | --- |
| `ForkJoinTask.invokeAll(t1, t2)` — static | Two `ForkJoinTask<?>` | `void` | Forks the tasks, waits for completion or an exception |
| `ForkJoinTask.invokeAll(tasks...)` — static | Varargs `ForkJoinTask<?>...` | `void` | Utility to execute multiple ForkJoinTasks |
| `ForkJoinTask.invokeAll(Collection<T>)` — static | Collection of `ForkJoinTask` | **The exact collection passed in** | Executes the task group and returns the same collection for convenience |
| `ForkJoinPool.invokeAll(Collection<Callable<T>>)` — instance | Collection of `Callable<T>` | `List<Future<T>>` | `ExecutorService` API to execute/await a batch of Callables |

**Do not write** `List<Future<Integer>> fs = ForkJoinTask.invokeAll(tasks)`. For `ForkJoinTask`'s collection overload, the return type is `Collection<T>` of the **original tasks**, not a new list of Futures; the other two overloads **return void**.

`ForkJoinPool` is an `ExecutorService`, so it **also has** `invokeAll(Collection<Callable<T>>)` like other executors. That is **a different method with different contracts for errors, interruption, and Futures**. A separate comparison example appears below.

### 2.1. The Word invoke Appears in Multiple Places

Distinguish four common cases:

- `pool.invoke(rootTask)`: runs **one root `ForkJoinTask`**, waits, and returns its result.
- `rootTask.invoke()`: a `ForkJoinTask` itself begins execution and awaits completion.
- `ForkJoinTask.invokeAll(left, right)`: utility executing **multiple ForkJoinTasks** and awaiting completion/errors.
- `pool.invokeAll(callables)`: `ExecutorService` API accepting a **Callable collection** and returning `List<Future<T>>`.

Never guess meaning solely from the word "invoke"; check the **class before the dot**, **parameter types**, and **return type**.

### 2.2. Why Call Static invokeAll Inside compute?

The natural pattern is for a root task to be executed by `ForkJoinPool`, and `compute()` then creates subtasks and calls `ForkJoinTask.invokeAll`. That way tasks are forked/joined as part of the work tree and leverage the pool's worker scheduling and work-stealing.

Do not create a `new ForkJoinPool` inside every leaf or every `invokeAll` call. The pool owner should manage lifecycle at the service/main level and only fork/compute/join inside the tree.

## 3. Two-Task Overload: invokeAll(left, right)

Abbreviated signature:

```java
public static void invokeAll(ForkJoinTask<?> t1, ForkJoinTask<?> t2);
```

This is an **API signature**, not a runnable program. It takes two tasks and **returns no result object**. Once the call completes **normally**, both tasks have `isDone()==true`, and you can call `join()` to get typed results.

If one branch fails with an unchecked exception, `invokeAll` can **rethrow the exception**; in that case, do **not** assume all siblings completed normally. Other tasks **may** be cancelled, still running, completed, or unstarted; check individual status if recovery needs to know.

### 3.1. Runnable Example: Sum from 1 to 16

Create `InvokeAllPairSumDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
public class InvokeAllPairSumDemo {
  static final class SumTask extends RecursiveTask<Long> {
    private static final long serialVersionUID=1L;
    private final long[] values;
    private final int lo,hi,threshold;
    private final AtomicInteger leaves;
    SumTask(long[] values,int lo,int hi,int threshold,AtomicInteger leaves){
      this.values=values;this.lo=lo;this.hi=hi;this.threshold=threshold;this.leaves=leaves;
    }
    @Override protected Long compute(){
      if(hi-lo<=threshold){
        leaves.incrementAndGet();
        long sum=0;for(int i=lo;i<hi;i++)sum=Math.addExact(sum,values[i]);
        return sum;
      }
      int mid=lo+(hi-lo)/2;
      SumTask left=new SumTask(values,lo,mid,threshold,leaves);
      SumTask right=new SumTask(values,mid,hi,threshold,leaves);
      ForkJoinTask.invokeAll(left,right);
      return Math.addExact(left.join(),right.join());
    }
  }
  public static void main(String[] args)throws Exception{
    long[] values=new long[16];
    for(int i=0;i<values.length;i++)values[i]=i+1L;
    AtomicInteger leaves=new AtomicInteger();
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      long sum=pool.invoke(new SumTask(values,0,values.length,4,leaves));
      System.out.println("sum="+sum);
      System.out.println("leaves="+leaves.get());
      System.out.println("parallelism="+pool.getParallelism());
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllPairSumDemo.java
java InvokeAllPairSumDemo
```

**Verified stdout:**

```text
sum=136
leaves=4
parallelism=4
```

Explanation:

1. Each task owns the range **[lo, hi)**, meaning inclusive of `lo` and exclusive of `hi`.
2. If the range has at most 4 elements, the leaf sums it directly; `leaves` uses `AtomicInteger` to count accurately across multiple worker threads.
3. If the range is larger, the task splits at `mid=lo+(hi-lo)/2`, creating `left` and `right`.
4. `ForkJoinTask.invokeAll(left,right)` coordinates **both** subtasks; the parent waits for them to complete normally before reading partial sums.
5. `left.join()`/`right.join()` provide the `long` results per `RecursiveTask<Long>`, without re-running already succeeded computations.
6. `Math.addExact` detects overflow per the demo's policy instead of letting `long` arithmetic wrap silently.
7. `pool.invoke(root)` is the boundary where the main thread awaits the whole tree; the dedicated pool is shut down in `finally`.

**Why exactly 4 leaves?** From 16 elements: 16 → two 8-element ranges → four 4-element ranges. Total `1+2+...+16=136`. Different worker schedules do not alter leaf count or sum because partitioning is fixed.

**Misinterpretation to avoid:** `parallelism=4` is only the target parallelism of the private pool, not proof that 4 threads ran simultaneously. `invokeAll` does not guarantee leaf order or completion order.

### 3.2. Do You Need join After invokeAll?

Yes, **if you want to retrieve typed results**. With `RecursiveTask<Long>`, `join()` returns `Long`. Two-task `invokeAll` returns `void` and does not create result variables for you.

Once `invokeAll` **returns normally**, normal `join` calls simply fetch the already-computed results; they do not "fork a second time." If `invokeAll` **threw an exception**, code after the call must not run as if results were available.

If the goal is solely waiting for two `RecursiveAction`s updating two data ranges, separate `join` calls are unnecessary after a normal `invokeAll` return.

### 3.3. Compared to fork-one/compute-one/join-one

Manual pattern:

```java
left.fork();
long rightSum = right.compute();
long leftSum = left.join();
return Math.addExact(leftSum, rightSum);
```

This is a snippet needing proper class and variables. It clearly expresses the intent to **fork one branch, use the current thread to compute the other, then join**. `ForkJoinTask.invokeAll(left,right)` is more concise when you want to **coordinate and await multiple tasks in a single step**.

Do not assume `invokeAll` is always faster than the manual pattern. Measure with your actual data size, threshold, core count, and implementation.

## 4. Varargs: invokeAll(task1, task2, task3, ...)

There can be three or more branches:

```java
ForkJoinTask.invokeAll(taskA, taskB, taskC);
```

This is a snippet. The varargs overload takes `ForkJoinTask<?>...`, returns `void`, and awaits completion or exception per API. The group of tasks **does not have to share the same generic result type**, because varargs uses a wildcard; however, if you plan to add results together, use tasks with compatible types and clear combine semantics.

### 4.1. Runnable Example: Three Squaring Tasks

Create `InvokeAllVarargsDemo.java`:

```java
import java.util.concurrent.*;
public class InvokeAllVarargsDemo {
  static final class SquareTask extends RecursiveTask<Integer> {
    private static final long serialVersionUID=1L;
    final int x;
    SquareTask(int x){this.x=x;}
    @Override protected Integer compute(){return Math.multiplyExact(x,x);}
  }
  static final class Root extends RecursiveTask<Integer> {
    private static final long serialVersionUID=1L;
    @Override protected Integer compute(){
      SquareTask a=new SquareTask(2),b=new SquareTask(3),c=new SquareTask(4);
      ForkJoinTask.invokeAll(a,b,c);
      System.out.println("all-done="+(a.isDone()&&b.isDone()&&c.isDone()));
      System.out.println("squares="+a.join()+","+b.join()+","+c.join());
      return a.join()+b.join()+c.join();
    }
  }
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(2);
    try{System.out.println("total="+pool.invoke(new Root()));}
    finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllVarargsDemo.java
java InvokeAllVarargsDemo
```

**Verified stdout:**

```text
all-done=true
squares=4,9,16
total=29
```

Analysis:

- Three `SquareTask`s return 4, 9, 16.
- The varargs call **does not return a list**; objects `a`, `b`, and `c` themselves hold the results.
- Once `invokeAll` returns normally, `isDone` is true for all three.
- `join` retrieves each value, and the total is `4+9+16=29`.
- The order of `squares` in stdout is the **code concatenation order `a,b,c`**, not the order tasks ran.

**Note on logging:** if each child prints its thread name or start order, stdout will vary across runs. In this example, output is printed from root **after `invokeAll` succeeds**, making the output deterministic.

### 4.2. Limits of Massive Varargs Calls

If you have 10,000 branches, do not stuff 10,000 arguments into one call or create one task per element. Use the **Collection overload**, or design a partition tree with large enough leaves. Varargs is convenient when task count is small and fixed at the call site.

For a single task, `task.invoke()` or `task.compute()` in the appropriate context is clearer than an `invokeAll` call wrapping one branch.

## 5. Collection: invokeAll(Collection<T>) When Branch Count Varies

Conceptual signature:

```java
public static <T extends ForkJoinTask<?>>
Collection<T> invokeAll(Collection<T> tasks);
```

This is an API signature, not a standalone program. The overload takes a **Collection of ForkJoinTasks** and **returns that same collection** for fluent chaining. It does not wrap each task in a new `Future`.

### 5.1. Runnable Example: A Collection of Four Tasks

Create `InvokeAllCollectionDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class InvokeAllCollectionDemo {
  static final class DoubleTask extends RecursiveTask<Integer>{
    private static final long serialVersionUID=1L;
    final int value;
    DoubleTask(int value){this.value=value;}
    @Override protected Integer compute(){return value*2;}
  }
  static final class Root extends RecursiveTask<Integer>{
    private static final long serialVersionUID=1L;
    @Override protected Integer compute(){
      List<DoubleTask> tasks=new ArrayList<>();
      for(int value=1;value<=4;value++)tasks.add(new DoubleTask(value));
      Collection<DoubleTask> returned=ForkJoinTask.invokeAll(tasks);
      int sum=0;for(DoubleTask t:tasks)sum+=t.join();
      System.out.println("same-collection="+(returned==tasks));
      System.out.println("all-done="+tasks.stream().allMatch(ForkJoinTask::isDone));
      System.out.println("task-count="+tasks.size());
      return sum;
    }
  }
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(3);
    try{System.out.println("sum="+pool.invoke(new Root()));}
    finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllCollectionDemo.java
java InvokeAllCollectionDemo
```

**Verified stdout:**

```text
same-collection=true
all-done=true
task-count=4
sum=20
```

Four tasks double 1, 2, 3, 4 → 2, 4, 6, 8 → sum 20. `returned == tasks` proves the **exact same collection object** is returned, matching the overload's contract.

**Never add/remove elements in the collection while `invokeAll` is running** and expect reliable results. Build the complete collection before calling, ensure no task references are `null`, and never share a task already running in another tree.

### 5.2. Collections Holding Tasks of Different Result Types

Because of the generic bound `T extends ForkJoinTask<?>`, you can pass a collection of heterogeneous ForkJoinTasks. However, mixing `RecursiveTask<Integer>` and `RecursiveTask<String>` in a `Collection<ForkJoinTask<?>>` makes combining results awkward and less type-safe.

**Recommendation:** if all subtasks represent the same kind of work, use `List<RangeSumTask>` or `List<ParseChunkTask>` instead of mixing types and casting results. If types differ, consider a record/typed result adapter or separate task groups.

## 6. RecursiveAction: invokeAll Just to Complete Multiple Branches

`RecursiveAction` is a `ForkJoinTask<Void>` performing actions (such as transforming an array region) without returning values for the parent to add. When regions do not overlap, `invokeAll` is very clear:

```java
ForkJoinTask.invokeAll(
    new ChangeSegment(data, 0, 2),
    new ChangeSegment(data, 2, 4)
);
// Upon normal return: both regions have finished updating.
```

This is a snippet where `ChangeSegment` is application-defined.

### 6.1. Runnable Example: Four Non-Overlapping Segments

Create `InvokeAllActionDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class InvokeAllActionDemo {
  static final class ChangeSegment extends RecursiveAction{
    private static final long serialVersionUID=1L;
    final int[] data;final int lo,hi;
    ChangeSegment(int[] data,int lo,int hi){this.data=data;this.lo=lo;this.hi=hi;}
    @Override protected void compute(){
      for(int i=lo;i<hi;i++)data[i]=Math.multiplyExact(data[i],3);
    }
  }
  static final class Root extends RecursiveAction{
    private static final long serialVersionUID=1L;
    final int[] data;Root(int[] data){this.data=data;}
    @Override protected void compute(){
      List<ChangeSegment> chunks=List.of(
        new ChangeSegment(data,0,2),new ChangeSegment(data,2,4),
        new ChangeSegment(data,4,6),new ChangeSegment(data,6,8));
      ForkJoinTask.invokeAll(chunks);
      System.out.println("done="+chunks.stream().allMatch(ForkJoinTask::isDone));
    }
  }
  public static void main(String[] args)throws Exception{
    int[] data={1,2,3,4,5,6,7,8};
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      pool.invoke(new Root(data));
      System.out.println("values="+Arrays.toString(data));
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllActionDemo.java
java InvokeAllActionDemo
```

**Verified stdout:**

```text
done=true
values=[3, 6, 9, 12, 15, 18, 21, 24]
```

Each `ChangeSegment` handles a disjoint slice of the array, and no two tasks write the same index. The parent uses `ForkJoinTask.invokeAll(chunks)` to wait for all four tasks to **complete normally**; only then does main read the array.

### 6.2. Safety Conditions When Branches Mutate Data

**Never infer "`ForkJoinTask` is thread-safe" ⇒ all data touched by tasks is automatically thread-safe.** The pool manages queues and scheduling; arrays, `ArrayList`, `HashMap`, and mutable objects still require ownership or synchronization rules.

For the array in this example:

- `[0,2)`, `[2,4)`, `[4,6)`, and `[6,8)` are **disjoint**.
- Every element is multiplied **once** by its owning task.
- `pool.invoke(root)` returns only after required branches finish.
- No consumer reads the array while branches are writing.
- `Math.multiplyExact` can throw; if it fails mid-way, **part of the array may already be modified** — Fork/Join does not roll back.

If "all-or-nothing" is needed, write to a separate output array and **publish the result only after success**, or use an appropriate transaction protocol. Relying on `invokeAll` alone for atomic transactions is wrong.

## 7. If One Task Fails: How Does invokeAll Behave?

Per `ForkJoinTask.invokeAll` Javadoc, the overloads:

- Fork the supplied tasks.
- Return when `isDone` holds for every task **or an unchecked exception is encountered**, in which case that exception is rethrown.
- If multiple tasks throw exceptions, **any one of them** may be thrown.
- When one task fails, other tasks **may be cancelled**.
- Upon **exceptional return**, the state of individual tasks **is not guaranteed**: some may have completed normally, failed, been cancelled, or remain unprocessed.

**Specifically:** do not write code like the following and assume you have a transaction:

```java
ForkJoinTask.invokeAll(updateA, updateB, updateC);
// Does NOT mean "either all commit or nothing is updated."
```

This is an illustrative snippet; operations with side effects may have already modified partial data even if another task fails.

### 7.1. Runnable Example: Exception Propagating to Root Caller

Create `InvokeAllFailureDemo.java`:

```java
import java.util.concurrent.*;
public class InvokeAllFailureDemo {
  static final class Work extends RecursiveTask<Integer>{
    private static final long serialVersionUID=1L;
    final int value;
    Work(int value){this.value=value;}
    @Override protected Integer compute(){
      if(value<0)throw new IllegalArgumentException("Negative work");
      return value*2;
    }
  }
  static final class Root extends RecursiveTask<Integer>{
    private static final long serialVersionUID=1L;
    @Override protected Integer compute(){
      Work good=new Work(2),bad=new Work(-1),other=new Work(3);
      ForkJoinTask.invokeAll(good,bad,other);
      return good.join()+bad.join()+other.join();
    }
  }
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(2);
    try{
      boolean failed=false;
      try{pool.invoke(new Root());}
      catch(RuntimeException ex){failed=true;}
      System.out.println("failure-propagated="+failed);
      System.out.println("pool-still-running="+!pool.isShutdown());
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllFailureDemo.java
java InvokeAllFailureDemo
```

**Verified stdout:**

```text
failure-propagated=true
pool-still-running=true
```

`bad` intentionally throws `IllegalArgumentException`, so the root call fails. Main catches `RuntimeException` and handles it. The pool **does not shut itself down** just because one task failed; the owner's `finally` block still shuts down the private pool.

**Do not assert sibling statuses in stdout.** Per Javadoc, when one task fails, `invokeAll` makes no promise about the fate of remaining tasks. A portable test **should not** assert `good.isCompletedNormally()==true` or `other.isCancelled()==true` without additional coordination.

**In production:** log the error with a correlation ID, mark the job failed, do not publish invalid aggregate output, and apply a status/recovery policy if side effects occurred. For pure computations without shared-state writes, discarding partial results is far easier than rolling back external side effects.

### 7.2. Checking Individual Task Status When Cleanup Is Needed

`ForkJoinTask` provides:

- `isDone()`: task reached a terminal state (normal or abnormal).
- `isCompletedNormally()`: task completed normally.
- `isCompletedAbnormally()`: completed abnormally, including exception or cancellation.
- `isCancelled()`: task was cancelled.
- `getException()`: exception details if applicable per state.

These calls **do not replace synchronization/recovery** for side effects and do not prove external data was rolled back. Define job state transitions up front.

### 7.3. How Do InterruptedException and Cancellation Differ?

`ForkJoinTask.join()` typically throws unchecked failures and **does not abort with `InterruptedException`** merely because the waiting thread was interrupted. `ForkJoinTask.get()`, per `Future` contract, can throw `InterruptedException`/`ExecutionException`.

Meanwhile, `ExecutorService.invokeAll(Collection<Callable<T>>)` is a **different** API, declared with `throws InterruptedException` and having rules to cancel unfinished tasks when the waiting thread is interrupted. Never apply those rules to static `ForkJoinTask.invokeAll`.

Likewise, `ForkJoinTask.cancel(true)` **does not guarantee interrupting a running worker** as many assume; cancellation usually requires CPU code to poll a custom token if controlled termination is needed.

## 8. Very Important: ForkJoinPool.invokeAll Is Not ForkJoinTask.invokeAll

When you have a set of `Callable<T>` tasks instead of custom `RecursiveTask<T>`s, `ForkJoinPool` (via `ExecutorService`) has the instance method:

```java
<T> List<Future<T>> invokeAll(Collection<? extends Callable<T>> tasks)
        throws InterruptedException;
```

This is an abbreviated API signature. It executes the Callables and **returns a list of Futures in the input collection's iterator order** once all tasks have finished; each `Future.get()` returns the result or throws `ExecutionException` if that task failed.

**Error-handling difference:** one failing Callable does not cause `ExecutorService.invokeAll` (untimed version) to immediately throw that business exception; it **waits for all tasks to finish**, and you inspect each `Future.get()` to detect errors.

### 8.1. Runnable Example: Batch of Callables via ForkJoinPool

Create `ExecutorInvokeAllContrastDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class ExecutorInvokeAllContrastDemo {
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(2);
    try{
      List<Callable<Integer>> callables=List.of(()->10,()->20,()->30);
      List<Future<Integer>> futures=pool.invokeAll(callables);
      int sum=0;for(Future<Integer> f:futures)sum+=f.get();
      System.out.println("futures-count="+futures.size());
      System.out.println("all-done="+futures.stream().allMatch(Future::isDone));
      System.out.println("callables-sum="+sum);
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ExecutorInvokeAllContrastDemo.java
java ExecutorInvokeAllContrastDemo
```

**Verified stdout:**

```text
futures-count=3
all-done=true
callables-sum=60
```

This is the **instance method `pool.invokeAll`**, with three `Callable<Integer>`s. You receive **`List<Future<Integer>>`** and call `get` to obtain `10+20+30=60`. There is no custom `RecursiveTask` and no static `ForkJoinTask.invokeAll`.

**Timed overload:**

```java
List<Future<Integer>> futures =
        pool.invokeAll(callables, 5, TimeUnit.SECONDS);
```

This is a snippet. Per `ExecutorService`, when the method returns, unfinished tasks are cancelled if the timeout expired; each `Future` may have succeeded, failed, or been cancelled. **Do not assume all results succeeded** just because `invokeAll` returned. In production, check `isCancelled`/`get` and define a policy for incomplete work.

### 8.2. Comparison Table for Result and Error Handling

| Property | Static ForkJoinTask.invokeAll | ExecutorService/ForkJoinPool.invokeAll |
| --- | --- | --- |
| Parameters | `ForkJoinTask` objects | `Callable<T>` objects |
| Return value | `void` or the same task Collection | `List<Future<T>>` |
| Retrieving task value | `task.join()` | `future.get()` |
| One task throws unchecked exception | `invokeAll` can throw immediately; sibling states unguaranteed | Method awaits entire batch; task failure surfaces at `Future.get` |
| Timed overload | No timeout parameter on basic static overloads | Has `invokeAll(tasks,timeout,unit)` |
| InterruptedException | `join` does not throw checked InterruptedException | `invokeAll` and `Future.get` can throw |
| Result ordering | Caller retains references/Collection | Futures in list follow iterator order |
| Best input fit | `RecursiveTask/RecursiveAction` trees | Independent `Callable` batches |
| Single root for whole job | Typically `pool.invoke(new Root(...))` | Directly `pool.invokeAll(callables)` |

## 9. invokeAll for Compound Reductions: One Split, Multiple Statistics

Summation is not the only reduction. You can compute `count`, `sum`, `min`, and `max` together with a `RecursiveTask<Stats>` and merge two child `Stats`.

A Java `record` is a relatively concise immutable container when components are primitives. Records are a modern Java feature (stabilized before Java 17), fitting Java 17+ nicely.

### 9.1. Runnable Example: Returning a Stats Record

Create `InvokeAllStatsDemo.java`:

```java
import java.util.concurrent.*;
public class InvokeAllStatsDemo {
  record Stats(long count,long sum,int min,int max){
    Stats merge(Stats other){
      return new Stats(count+other.count,Math.addExact(sum,other.sum),
        Math.min(min,other.min),Math.max(max,other.max));
    }
  }
  static final class StatsTask extends RecursiveTask<Stats>{
    private static final long serialVersionUID=1L;
    final int[] data;final int lo,hi;
    StatsTask(int[] data,int lo,int hi){this.data=data;this.lo=lo;this.hi=hi;}
    @Override protected Stats compute(){
      if(hi-lo<=2){
        if(hi==lo)return new Stats(0,0,Integer.MAX_VALUE,Integer.MIN_VALUE);
        long sum=0;int min=Integer.MAX_VALUE,max=Integer.MIN_VALUE;
        for(int i=lo;i<hi;i++){sum=Math.addExact(sum,data[i]);min=Math.min(min,data[i]);max=Math.max(max,data[i]);}
        return new Stats(hi-lo,sum,min,max);
      }
      int mid=lo+(hi-lo)/2;
      StatsTask a=new StatsTask(data,lo,mid),b=new StatsTask(data,mid,hi);
      ForkJoinTask.invokeAll(a,b);
      return a.join().merge(b.join());
    }
  }
  public static void main(String[] args)throws Exception{
    int[] data={-3,10,8,1,0,2};
    ForkJoinPool pool=new ForkJoinPool(3);
    try{
      Stats result=pool.invoke(new StatsTask(data,0,data.length));
      System.out.println("count="+result.count());
      System.out.println("sum="+result.sum());
      System.out.println("min="+result.min());
      System.out.println("max="+result.max());
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllStatsDemo.java
java InvokeAllStatsDemo
```

**Verified stdout:**

```text
count=6
sum=18
min=-3
max=10
```

This is a recursive `invokeAll(a,b)` tree. Each leaf returns a `Stats` for its range; the parent receives two records and merges them via the reduction operations. Nothing writes to a shared `ArrayList` or non-thread-safe map.

**Limitation:** `Stats(0,0,Integer.MAX_VALUE,Integer.MIN_VALUE)` uses two sentinels as identities for min/max; this is an internal design choice. If a public API needs to distinguish "no min/max because collection is empty," treat `count=0` specially, use `OptionalInt`, or throw per business contract — never expose fake sentinel min/max values.

### 9.2. Associativity and Precision

`Math.min`/`Math.max` are properly associative for `int`. `sum` with `long` requires an overflow policy. `Math.addExact` catches overflow during combine, yet on datasets mixing huge positive and negative numbers, **a different grouping order might overflow intermediately even when the final mathematical sum fits**.

If inputs have wide ranges, use `BigInteger` or bounded-range proofs instead of changing tree shapes assuming all numeric semantics stay identical.

For `double`/`float`, different addition order changes rounding. If bit-for-bit reproducibility is required, do not combine in non-deterministic execution order. If bounded error is acceptable, specify tolerance/algorithm per domain.

## 10. Batch Splitting with Collections: Avoiding Per-Element Tasks

`invokeAll(Collection)` is useful when child task count is computed from input, e.g., an array of N elements where each task processes a `chunkSize` block.

```text
N = 24; chunkSize = 6

Task 1: [ 0,  6)
Task 2: [ 6, 12)
Task 3: [12, 18)
Task 4: [18, 24)

ForkJoinTask.invokeAll(List.of(t1, t2, t3, t4))
After normal completion: join each task and sum results.
```

**You must validate** `chunkSize > 0`. If `chunkSize=0`, the batch loop will not advance and will spin infinitely; if `chunkSize` is negative, severe offset bugs can occur.

### 10.1. Runnable Example: Dynamically Built Collection

Create `InvokeAllChunkBatchDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class InvokeAllChunkBatchDemo {
  static final class ChunkSum extends RecursiveTask<Long>{
    private static final long serialVersionUID=1L;
    final int[] data;final int lo,hi;
    ChunkSum(int[] data,int lo,int hi){this.data=data;this.lo=lo;this.hi=hi;}
    @Override protected Long compute(){
      long result=0;for(int i=lo;i<hi;i++)result+=data[i];
      return result;
    }
  }
  static final class Batch extends RecursiveTask<Long>{
    private static final long serialVersionUID=1L;
    final int[] data;final int chunkSize;
    Batch(int[] data,int chunkSize){this.data=data;this.chunkSize=chunkSize;}
    @Override protected Long compute(){
      if(chunkSize<=0)throw new IllegalArgumentException("chunkSize must be positive");
      List<ChunkSum> tasks=new ArrayList<>();
      for(int lo=0;lo<data.length;lo+=chunkSize){
        tasks.add(new ChunkSum(data,lo,Math.min(data.length,lo+chunkSize)));
      }
      ForkJoinTask.invokeAll(tasks);
      long sum=0;for(ChunkSum task:tasks)sum+=task.join();
      System.out.println("chunks="+tasks.size());
      return sum;
    }
  }
  public static void main(String[] args)throws Exception{
    int[] data=new int[24];for(int i=0;i<data.length;i++)data[i]=i+1;
    ForkJoinPool pool=new ForkJoinPool(4);
    try{
      System.out.println("sum="+pool.invoke(new Batch(data,6)));
      System.out.println("empty-sum="+pool.invoke(new Batch(new int[0],6)));
    }finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllChunkBatchDemo.java
java InvokeAllChunkBatchDemo
```

**Verified stdout:**

```text
chunks=4
sum=300
chunks=0
empty-sum=0
```

This sums 1 through 24, yielding 300. Since `24/6=4`, there are four tasks. Empty array input builds an **empty collection**, which is valid: `invokeAll(tasks)` forks zero tasks, and the reduction identity is 0.

**Note:** for 24 elements, a simple `for` loop is fast. The demo tests collection mechanics and reduction identity, not claiming Fork/Join speeds up tiny inputs.

### 10.2. Granularity: How to Choose chunkSize?

With `chunkSize=1` and millions of elements, you create **millions of task objects**, letting GC, allocation, and scheduling dominate. With chunks too large, just a few tasks leave workers underutilized.

Balance:

- Per-element processing cost.
- Real CPU cores and container quotas.
- Cost of task creation, `invokeAll`, and joining.
- Cache locality, memory bandwidth, and buffer size.
- Load imbalance across chunks.
- Result combining cost and type boxing.
- Memory required to hold the task collection.

A practical rule is that **each leaf should perform enough useful computation to offset overhead**, while total task count stays high enough for workers to share work. Still, **there is no universal leaf/chunk number for every workload**: benchmark on target data.

### 10.3. Scalability of a Huge Collection

Calling `invokeAll` on an enormous collection still creates and holds all task objects and coordination state. For massive datasets, consider:

- A recursive tree guided by threshold.
- Splitting into bounded batches.
- Pipelines with backpressure and in-flight job limits.
- Another reduction tool (`IntStream`/`LongStream`/parallel stream) if suitable.
- Sequential execution when computation is simple, data is small, or memory bandwidth is saturated.

Do not think of `invokeAll` as automatically throttling task objects, RAM usage, or input quotas.

## 11. Edge Cases: Empty Collections and Null Tasks

The API enforces important validations:

- `ForkJoinTask.invokeAll((Collection<T>)null)` → `NullPointerException`.
- Collection containing a `null` task → `NullPointerException`.
- Two-task overload receiving `null` → `NullPointerException`.
- Empty collection / empty varargs are accepted; zero work is performed.
- A task already completed in another tree must not be arbitrarily reused like a repeatable command; generally create a **new task instance per run**.

### 11.1. Runnable Example: Empty Collections and Null Inputs

Create `InvokeAllEmptyAndValidationDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class InvokeAllEmptyAndValidationDemo {
  static final class Root extends RecursiveTask<Integer>{
    private static final long serialVersionUID=1L;
    @Override protected Integer compute(){
      List<ForkJoinTask<?>> none=new ArrayList<>();
      Collection<ForkJoinTask<?>> returned=ForkJoinTask.invokeAll(none);
      ForkJoinTask.invokeAll(new ForkJoinTask<?>[0]);
      System.out.println("empty-same-reference="+(returned==none));
      System.out.println("empty-size="+returned.size());
      boolean nullRejected=false;
      try{ForkJoinTask.invokeAll((ForkJoinTask<?>)null,new RecursiveTask<Integer>(){
        private static final long serialVersionUID=1L;
        @Override protected Integer compute(){return 1;}
      });}catch(NullPointerException ex){nullRejected=true;}
      System.out.println("null-rejected="+nullRejected);
      return 0;
    }
  }
  public static void main(String[] args)throws Exception{
    ForkJoinPool pool=new ForkJoinPool(2);
    try{System.out.println("result="+pool.invoke(new Root()));}
    finally{pool.shutdown();pool.awaitTermination(5,TimeUnit.SECONDS);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllEmptyAndValidationDemo.java
java InvokeAllEmptyAndValidationDemo
```

**Verified stdout:**

```text
empty-same-reference=true
empty-size=0
null-rejected=true
result=0
```

`null` elements are proactively checked; the program does **not** treat `null` as "skip task." In practice, do not rely on an exception happening at a fixed index after some tasks have already been forked. Validate the entire collection before calling if side effects or partial execution matter.

### 11.2. Do Not Mutate the Task List During Execution

With a shared collection, if another thread adds/removes tasks while `invokeAll` runs, consistency issues or fail-fast exceptions can arise depending on the collection. The API does not promise to take a safe snapshot for you.

In multi-producer systems, **collect tasks into an immutable list/snapshot** before submitting the batch; never allow producers to mutate a batch collection while it executes.

## 12. Results, Visibility, and Ordering

### 12.1. Task Scheduling Does Not Guarantee Order

`invokeAll(taskA,taskB,taskC)` does not guarantee:

- A always starts before B.
- B always finishes before C.
- A runs on thread 1.
- Each task spawns a new thread.
- Concurrent tasks always equal `getParallelism`.
- Every task is "stolen" once or at all.

**Never print from inside each task to stdout and assert a fixed order**. Test the **computed output**; if business rules require order, combine by defined index/offset.

### 12.2. Join Provides Result Visibility

Once `ForkJoinTask.invokeAll` returns **normally**, every task is `isDone` and `join` returns its result. You may read updated data safely per `ForkJoinTask` synchronization rules, provided no other thread keeps mutating the data outside the protocol.

**Never** read a shared output array before the root finishes while subtasks are still writing. **Never** have multiple tasks call `add` concurrently on a plain `ArrayList`, as it is not thread-safe.

### 12.3. Return Type of RecursiveAction

`RecursiveAction` has no application-level return value; it is `ForkJoinTask<Void>`. When static `invokeAll` returns normally, the action's work is done. Do not force `join` to return a `String` or `Integer` just to indicate completion.

### 12.4. Combining Order When Reproducibility Matters

Truly associative combine operations (`Math.max`, bounded integer sum) can merge in tree order. For string or byte-array concatenation, branch order **matters**: combine results by offset, not callback completion order.

With floating-point, addition suffers rounding, so altering reduction order can change bit-level results. If strict stability is required, define evaluation order, numeric algorithm, and comparison policy.

## 13. Work-Stealing, Pool, and Performance

`ForkJoinPool` uses **work stealing**, letting idle workers pull pending tasks from other workers. Divide-and-conquer fits because a task can fork one branch and run the other itself.

`invokeAll` reduces coordination boilerplate when many tasks must execute. Still:

- It incurs scheduling and join overhead.
- Task count can vastly exceed worker count.
- High parallelism does not guarantee speedup if memory is the bottleneck.
- Unbalanced branches can leave workers unevenly loaded.
- If leaves perform blocking I/O, database waits, or contended locks, work stealing cannot fix non-CPU bottlenecks.
- Do not infer speed from `getStealCount()` or `getQueuedTaskCount()` at a single instant.

### 13.1. Pool Selection Pattern

A **private pool** fits when a subsystem needs explicit isolation, quotas, or lifecycle:

```java
ForkJoinPool pool = new ForkJoinPool(4);
try {
    Result result = pool.invoke(rootTask);
    // Use completed result.
} finally {
    pool.shutdown();
}
```

This is a snippet. In a long-lived service, create the pool once and reuse it; never create a pool per request or per leaf. On Java 17, use `shutdown`/`awaitTermination`; avoid `ForkJoinPool.close()` in code targeting Java 17 since `close()` was added in newer versions.

**Common pool:** `ForkJoinPool.commonPool()` is shared across components. It suits short CPU jobs and is JVM-managed; your module **must not shut down the common pool**. When SLAs or tenant isolation matter, a dedicated pool is preferable.

### 13.2. How to Benchmark Meaningfully

Measure a **sequential baseline**, then compare `fork-one-compute-one-join`, `invokeAll`, parallel streams, and various thresholds. When measuring:

1. Use large, varied data resembling production.
2. Warm up JIT and avoid measuring initial class loading.
3. Exclude array/random generation from computation timing.
4. Track allocation/GC, CPU, throughput, and tail latency.
5. Test inputs with realistic cache locality and memory bandwidth.
6. Match workload parallelism to container/CPU quotas, not just host cores.
7. Verify correctness against the baseline after each trial.
8. Avoid concluding from a single `System.nanoTime` call on a tiny demo.
9. Use JMH for controlled microbenchmarks.
10. Measure **result-combining cost** as well, not just child execution time.

**There is no guarantee** `invokeAll` outperforms `fork()/compute()/join()` in every problem. Choose clear semantics and measure before "optimizing" on intuition.

## 14. Exceptions, Cancellation, and Partially Updated Data

A failing `invokeAll` has two layers to distinguish.

**Task layer:** a child throws an unchecked exception, is cancelled, or causes partial side effects.

**Job layer:** the root task can propagate the error to the caller, yet the pool does not automatically roll back databases, files, or arrays; siblings may or may not have completed.

Production guidelines:

- For **pure computations**, return immutable partial results; publish only when the entire root succeeds.
- For mutable arrays, partition **disjoint ranges**; if atomic publishing is required, use a separate output array.
- For database/network writes, Fork/Join does not replace transactions or idempotency.
- When an exception occurs, do not assume every sibling was cancelled or finished.
- If using a cancellation token, use `AtomicBoolean`/`volatile` for visibility.
- Never use `Thread.stop` or legacy APIs to force-stop tasks; they are unsafe.
- Never re-run a completed `ForkJoinTask` by passing the same object back to `invokeAll` expecting `compute` to run again.
- Define a failure policy: fail-fast, collect errors, best-effort partial result, or all-or-nothing depending on the problem.

### 14.1. What If You Want to Collect All Errors Instead of Fail-Fast?

Static `ForkJoinTask.invokeAll` **is not a utility to "collect all exceptions into a list."** To obtain per-branch success/failure outcomes, you can:

- Catch **expected business errors** inside each task and return a `Success/Failure` result type, avoiding abnormal task failure.
- Use `ExecutorService.invokeAll` to get a `Future` per Callable, then inspect every `get` and collect `ExecutionException.getCause()` — still handling interruption and avoiding failing the entire job on one error if the domain permits.
- Use `CompletableFuture.allOf` when tasks are managed as CompletableFutures needing coordination, noting different API/semantics and that it still does not handle rollback/cancellation underneath.
- Never catch broad `Throwable` inside every leaf and silently treat JVM `Error`s as normal data. Distinguish recoverable domain errors from severe infrastructure/JVM errors.

### 14.2. Never Join on a Cyclic Dependency

Structurally wrong:

```text
Task A: invokeAll(B, C) → waits on B and C
Task B: waits on Future A or a lock held by A
Task C: completes quickly
Task A: cannot return because B cannot progress
```

`ForkJoinPool` with work stealing **cannot break dependency cycles automatically**. Keep the parent→children graph acyclic, and avoid holding locks needed by children when calling `invokeAll`/`join`.

### 14.3. Bounded Work and Untrusted Input

Never let client requests spawn millions of tasks until the JVM runs out of RAM. Enforce:

- Input size quotas (element count, byte size).
- Validated positive chunk thresholds.
- Service-level caps on active jobs; **pool parallelism does not limit task object count**.
- Request deadlines, cancellation tokens, and cleanup policies.
- Metrics for queue size, running workers, latency, and exceptions.
- Backpressure/rejection when the system is busy.
- Data ownership protection and validation before publishing output.

## 15. Testing and QA

When writing tests for `invokeAll`, **do not assume thread execution order**. A strong test suite should verify:

1. Array sum after fork/join equals the sequential baseline.
2. Both the two-task and varargs overloads yield accurate results.
3. The collection overload returns the exact input collection object.
4. After a **normal return**, all tasks in the group are `isDone`.
5. Two `RecursiveAction`s / multiple segments never write overlapping indices.
6. Empty inputs match the problem's identity, e.g., sum=0.
7. Null tasks are rejected rather than treated as "skip."
8. A failing task causes the root to report failure, without asserting all siblings were cancelled.
9. Results stay identical across parallelism=1, 2, 4 when combine semantics are valid.
10. Threshold=1/4/16 alters leaf count **without changing correctness**.
11. Negative inputs and overflow cases are handled explicitly.
12. Nested tasks never accidentally create cyclic waits.
13. Tasks with side effects are never automatically treated as transactions.
14. Dedicated pools shut down properly without stopping the common pool.
15. Tests never rely on steal count or task execution order.
16. With real data, benchmark and monitor resource usage.

### 15.1. Running All Nine Programs

Each program in this lesson is a standalone `.java` file named identically to its `public class`. Compile each file:

```bash
javac -encoding UTF-8 -Xlint:all InvokeAllPairSumDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllVarargsDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllCollectionDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllActionDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllFailureDemo.java
javac -encoding UTF-8 -Xlint:all ExecutorInvokeAllContrastDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllStatsDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllChunkBatchDemo.java
javac -encoding UTF-8 -Xlint:all InvokeAllEmptyAndValidationDemo.java
```

Then run the desired class:

```bash
java InvokeAllPairSumDemo
```

The code uses standard JDK 17+ APIs without Maven/Gradle or external dependencies. All stdouts shown were verified by running the code. Shorter snippets outside the `public class` blocks are **illustrative**, not complete source files.

### 15.2. Stress Testing Without False Assumptions

Do not assert "task1 always runs before task2" — scheduling is unguaranteed. Do not assert active worker count always equals configured parallelism — worker availability fluctuates. Never `sleep(10)` and assume tasks finished — use `pool.invoke(root)`, `join`, or `Future.get(timeout)` in an appropriate harness.

For disjoint-range mutation code, compare the entire output array after root completion. For reductions, compare exact results on bounded integers or domain tolerance contracts on floating-point.

## 16. Common Anti-Patterns

| Anti-Pattern | Issue | Fix |
| --- | --- | --- |
| Calling `ForkJoinTask.invokeAll` expecting `List<Future>` | Wrong overload/return type | Keep task references and call `join` |
| Mistaking `pool.invokeAll(callables)` for the static task utility | Two distinct APIs | Check class and parameter types |
| Treating "invokeAll finished" as an all-or-nothing transaction | Side effects are not rolled back | Separate output, publish after success |
| Task fails yet reading all siblings as succeeded | Post-exception states are unguaranteed | Check status / recovery policy |
| Asserting siblings always get cancelled on failure | Not promised by Javadoc | Do not rely on cancellation order |
| Creating one task per tiny item | High overhead/GC | Chunk threshold, batching |
| Missing base case in `RecursiveTask` | Infinite recursion / task explosion | Size-reducing stopping condition |
| Mixing task types and blindly casting results | `ClassCastException` / brittle | Type-safe collections and explicit results |
| Using a mutable collection modified by another thread | Inconsistent batch snapshot | Immutable snapshot before submit |
| Passing a `null` task to mean "no work" | `NullPointerException` | Filter nulls up front, use empty collection |
| Reusing a completed task for a new run | Does not re-execute like a fresh task | Create a new task instance |
| Calling `new ForkJoinPool` inside every `compute` | Exhausts threads/resources | Use a service-level pool |
| Shutting down the common pool after a batch | Affects shared resource or no-op | Only shut down dedicated pools |
| Two `RecursiveAction`s writing the same index | Data race/corruption | Disjoint ranges / synchronization |
| Reading array before root completes | Sees incomplete state | Join/invoke root before reading |
| Every leaf calling unsynchronized `ArrayList.add` | Collection is not thread-safe | Partial results then merge |
| Multiple tasks holding the same lock while computing | Near-sequential, deadlock risk | Minimize shared mutation |
| Blocking I/O/JDBC inside hot leaves | Ties up CPU workers | Appropriate executor / I/O model |
| Adding infinite workers to "fix deadlock" | Cannot break wait-for cycle | Fix dependency graph |
| Ignoring overflow / reduction order | Wrong business data | Numeric contract and tests |
| Timing a single run on 10 elements | Unreliable conclusion | JMH / representative workload |
| Using `getStealCount` for correctness | Runtime diagnostic metric | Compare output data |
| Letting clients choose unbounded task input sizes | CPU/RAM DoS | Quotas/backpressure |

## 17. Code Review Checklist for invokeAll

1. Are you calling **static `ForkJoinTask.invokeAll`** or **instance `ForkJoinPool.invokeAll`**?
2. Are the arguments `ForkJoinTask` objects or `Callable`s? What is the return type?
3. Does every task have independent work or an acyclic DAG dependency?
4. Are there a base case and positive threshold guaranteeing termination?
5. Does every split yield non-overlapping intervals?
6. Is `mid=lo+(hi-lo)/2` used to avoid midpoint overflow?
7. Do you avoid holding locks while awaiting `invokeAll`/`join`?
8. Is it clear that `invokeAll` does not combine results for you?
9. For `RecursiveTask`, do you `join` with the right type after normal return?
10. For `RecursiveAction`, do you await completion before reading shared output?
11. Is **exceptional return** handled without assuming all siblings finished cleanly?
12. Is the code free of assumptions about task execution/completion order?
13. Is shared mutable data protected or partitioned into disjoint ranges?
14. Is input snapshotted or ownership enforced if other threads can mutate it?
15. Are identity elements and reduction semantics exact for empty inputs?
16. Does `Math.max` avoid wrong identities on negative data?
17. Are overflow/rounding and domain reproducibility addressed?
18. Are null collections/elements validated before causing side effects?
19. Is modifying the collection while `invokeAll` executes avoided?
20. Is reusing completed task objects for new jobs avoided?
21. Is chunk threshold backed by measurements rather than copied blindly from demos?
22. Are in-flight jobs/tasks and retained bytes/objects bounded?
23. Is long blocking I/O kept out of the CPU-bound fork/join pool?
24. If using `commonPool`, is resource sharing across workloads understood?
25. If using a dedicated pool, is there proper ownership and shutdown/await?
26. Are APIs exclusive to newer JDKs avoided when promising Java 17 compatibility?
27. Are a sequential baseline and boundary cases used to test correctness?
28. Is it understood that static `invokeAll` lacks a timed overload like `ExecutorService`?
29. Are interruption/cancellation policies tailored to each API?
30. Are success and failure treated as distinct lifecycle paths?
31. Are speedup claims backed by benchmarks?
32. Are data, buffers, and pools cleaned up even when exceptions occur?

## 18. Practice Exercises

**Exercise 1 — Pair of tasks.** Run `InvokeAllPairSumDemo` with threshold=2. Predict leaf count and check stdout; explain why the sum remains 136.

**Exercise 2 — Only one task returns a specific stat.** Modify the pair program so one branch computes sum and the other counts elements, returning a record holding both. Verify the merge contract.

**Exercise 3 — Varargs.** Run `InvokeAllVarargsDemo` with four `SquareTask`s from 2 to 5. Verify all are `isDone` after normal return and check the sum of squares.

**Exercise 4 — Collection.** Run `InvokeAllCollectionDemo` with 10 tasks and check `returned == tasks`. Why isn't it a new `List<Future<Integer>>`?

**Exercise 5 — RecursiveAction.** Run `InvokeAllActionDemo` on a 100-element array split into unevenly sized intervals. Verify every element is multiplied exactly once.

**Exercise 6 — Exception.** Run `InvokeAllFailureDemo`. Have multiple tasks throw exceptions and explain why the API promises neither which specific exception is thrown nor exact sibling states.

**Exercise 7 — ExecutorService contrast.** Run `ExecutorInvokeAllContrastDemo`, adding a Callable that throws `IllegalArgumentException`; observe `pool.invokeAll` returning the Futures list and which `Future.get` throws `ExecutionException`.

**Exercise 8 — Timed ExecutorService.invokeAll.** Design a test with tasks awaiting a latch (use a deadline so CI never hangs); call `pool.invokeAll(tasks,timeout,unit)` and inspect `isCancelled` per contract. Contrast with static `ForkJoinTask.invokeAll` having no timed overload.

**Exercise 9 — Stats.** Run `InvokeAllStatsDemo` with arrays containing negatives, positives, and duplicates. Add `countPositive` / `average` fields and explicitly define empty-array behavior.

**Exercise 10 — Merge sort.** Use `ForkJoinTask.invokeAll(leftSort,rightSort)` at each node, then merge the two sorted halves upon success. Compare against `Arrays.sort` on random data.

**Exercise 11 — Batching.** Run `InvokeAllChunkBatchDemo` with 25 elements and `chunkSize=6`. Determine exact chunk count/intervals and sum without guessing task execution order.

**Exercise 12 — Invalid chunkSize.** Try `chunkSize=0` and `-1`, ensuring `IllegalArgumentException` is thrown instead of running a non-advancing loop.

**Exercise 13 — Empty tasks.** Run `InvokeAllEmptyAndValidationDemo`. Explain the difference between a valid empty collection and an invalid null element.

**Exercise 14 — Cancellation.** Cancel a `RecursiveTask` before running and call `join()`; observe `CancellationException`. Do not claim `cancel(true)` interrupts running workers.

**Exercise 15 — Failure and side effects.** Design a `RecursiveAction` writing to a separate output array; if one task fails, do not publish the array. Explain why `invokeAll` does not auto-rollback modified data.

**Exercise 16 — Associativity.** Compare integer addition, max, subtraction, string concatenation, and double sum. Which combine operations are safe when changing tree shape or merge order?

**Exercise 17 — CommonPool vs. dedicated pool.** Run the same tree on `ForkJoinPool.commonPool()` and on a private pool, comparing correctness and metrics. Never call shutdown on `commonPool` from a module.

**Exercise 18 — Performance.** Using JMH, compare a sequential loop, manual fork-one/compute-one/join-one, `ForkJoinTask.invokeAll`, and parallel stream for `N=10³/10⁶/10⁷`; measure speedup, allocations, and CPU utilization.

**Exercise 19 — Thread safety.** Create two tasks writing overlapping indices (sandbox), spot the data race, then fix it using disjoint ranges or immutable partial results.

**Exercise 20 — Production review.** Design a CPU-bound batch processor handling large client-supplied inputs: validate sizes, chunk thresholds, quotas, executor ownership, exception aggregation, graceful shutdown, metrics, and rollback/publish policy.

## 19. Summary

- `ForkJoinTask.invokeAll` is a utility to **execute and coordinate multiple `ForkJoinTask`s** under divide and conquer.
- There are **three static overloads**: two tasks (`void`), varargs (`void`), and collection (**returns the same collection**).
- Upon **normal return**, the task group has completed; with `RecursiveTask<V>` call `join()` to retrieve typed results, while with `RecursiveAction` knowing all actions finished may suffice.
- When one task fails, `invokeAll` **can throw an unchecked exception immediately** and sibling states **are not guaranteed**; there is no automatic transaction/rollback.
- **Do not confuse** it with `ForkJoinPool.invokeAll(Collection<Callable<T>>)` from `ExecutorService`, which returns `List<Future<T>>` and has distinct timeout/interruption overloads.
- Work stealing helps distribute tasks, yet **does not guarantee speedup, ordering, active thread counts, or safety of shared mutable state**.
- Thresholds, non-overlap, valid combining, overflow, errors, and cancellation determine problem correctness.
- For large collections, manage chunking, task counts, quotas, and backpressure; one task per tiny element causes heavy overhead.
- Compare against parallel streams, `Arrays.parallelSort`, and sequential loops, choosing APIs by real requirements and benchmarks.
- Examples use **current Java 17+ APIs**, avoiding legacy techniques.

## Official Documentation

- [ForkJoinTask — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): three static `invokeAll` overloads, `join`, exception and cancellation semantics.
- [ForkJoinTask — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): documentation for modern Java LTS releases.
- [ForkJoinPool — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): pool invoke, pool invokeAll, work stealing, parallelism, and lifecycle.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): `invokeAll(Collection<Callable<T>>)`, timed overload, and Future ordering.
- [RecursiveTask — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveTask.html): value-returning task.
- [RecursiveAction — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveAction.html): non-value-returning task.
- [Future — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, cancellation, and errors.
- [Arrays — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `sort`, `parallelSort`.
- [Math — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html): `addExact`, `multiplyExact`, and overflow detection policies.