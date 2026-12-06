# Single-Thread Confinement and Sharing Risks

`StringBuilder` is designed for efficient text accumulation and editing within a single execution flow. Methods such as `append()`, `insert()`, `delete()`, and `toString()` do not automatically synchronize for multiple threads to access safely. If one thread modifies a builder while another thread reads or modifies the same object without a coordination mechanism, the program can encounter data races, inconsistent results, and hard-to-reproduce bugs.

An appropriate design is usually **each task owning its own builder**, completing the content, and then passing an immutable `String` across thread boundaries. Only use a shared builder when there is a real need and every related read/write operation is protected by the same synchronization mechanism. Distinguish safe publication of a reference from the safety of subsequent content modifications.

This lesson belongs to the **StringBuilder** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations that still apply in modern Java; this lesson focuses on thread confinement, the Java Memory Model, executors, queues, and how to manage buffers in multithreaded applications.

## 1. StringBuilder is not thread-safe

`StringBuilder` is a mutable object and does not synchronize its operations. If multiple threads call methods on the same instance without coordination, the application has no guarantee about the result.

Example with a race condition:

```java
StringBuilder shared = new StringBuilder();

Thread first = new Thread(() -> shared.append("A"));
Thread second = new Thread(() -> shared.append("B"));

first.start();
second.start();
```

Two threads concurrently modify the same buffer. There is no contract guaranteeing the final order or result for this program. Do not rely on running it a few times and seeing the expected string to conclude it is safe.

Even if there is only one writer thread and one reader thread, reading concurrently with writing is still unsynchronized sharing. Read methods such as `length()`, `charAt()`, and `toString()` must also participate in a safe protocol if the builder is being modified in another thread.

## 2. What is thread confinement?

Thread confinement means a mutable object is owned and manipulated by only one thread during a defined period. With `StringBuilder`, this is usually the simplest approach:

```java
String buildMessage(String user, int count) {
    StringBuilder builder = new StringBuilder();
    builder.append("user=").append(user);
    builder.append(", count=").append(count);
    return builder.toString();
}
```

Each method call creates its own builder on the execution thread's stack. If the method is called concurrently by multiple threads, each call has its own instance; threads do not concurrently modify the same builder.

Note: an object does not automatically become thread-confined merely because its reference variable is declared locally. If the builder escapes outward through a field, callback, closure, or return to the caller, ownership can become shared. Control where references escape from the scope that created them.

## 3. Using a local builder inside each task

In an executor, create the builder inside the task so each execution has its own buffer:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

List<Future<String>> futures = new ArrayList<>();
for (int i = 0; i < 10; i++) {
    final int taskId = i;
    futures.add(executor.submit(() -> {
        StringBuilder builder = new StringBuilder();
        builder.append("task=").append(taskId);
        builder.append(", state=done");
        return builder.toString();
    }));
}

for (Future<String> future : futures) {
    System.out.println(future.get());
}

executor.shutdown();
```

The builder only lives while the task builds the result. The task returns a `String`; the caller does not receive a reference to the mutable builder. `Future.get()` retrieves the result after the task completes and has memory consistency guarantees between actions in the task and actions following the corresponding get.

In production code, shutdown management and handling of `InterruptedException`/`ExecutionException` are needed according to the application lifecycle. The example above focuses on builder ownership.

## 4. Passing results across thread boundaries using String

`String` is immutable, so it is suitable as a result after building completes:

```java
StringBuilder builder = new StringBuilder();
builder.append("order=").append(orderId);
builder.append(", status=accepted");

String result = builder.toString();
resultQueue.put(result);
```

The receiving thread takes the `String` from the queue and cannot modify that string's content. `BlockingQueue` provides memory consistency guarantees: actions before placing an element into the queue happen-before actions after another thread accesses or removes that element.

Immutability does not automatically mean every way of passing references is safe. A safe publication mechanism such as `BlockingQueue`, `Future.get()`, a volatile reference, proper final-field construction, or a lock is needed so the receiving thread observes a fully constructed object.

## 5. toString() does not make concurrent reads safe

When a builder is not being modified by another thread, `toString()` creates a `String` representing the content at the time of the call. However, if one thread is appending while another thread calls `toString()`, converting to String does not automatically synchronize the two threads.

Do not use the pattern:

```java
// Thread A
shared.append("more");

// Thread B
String snapshot = shared.toString();
```

without a shared synchronization mechanism. Calling `toString()` is not a guaranteed atomic snapshot operation on a builder being modified concurrently.

If a snapshot of a shared builder is needed, take the snapshot inside the same critical section as the modification operations:

```java
String snapshot;
synchronized (lock) {
    snapshot = shared.toString();
}
publish(snapshot);
```

Every writer must use that same `lock` when modifying the builder. Locking only on the reader side is not enough. Perform publishing or callbacks outside the critical section if holding the lock during them is unnecessary; avoid holding a lock when calling external code that might block or call back into the owning class.

## 6. Safe publication differs from thread safety

Safe publication ensures the receiving thread can see the published initial state. It does not make a mutable object thread-safe after publication.

For example, writing a builder reference to a volatile field can publish the initialized object:

```java
private volatile StringBuilder published;

void createAndPublish() {
    StringBuilder builder = new StringBuilder("ready");
    published = builder;
}
```

Another thread reading `published` has a mechanism to observe the publication according to volatile semantics. However, if that thread and the creating thread continue concurrently modifying the builder after publication, those modifications still require separate synchronization. Marking the reference volatile does not make `append()` methods atomic or thread-safe.

Similarly, placing a builder in a `final` field of a properly constructed object helps safely publish the initial state, but does not protect mutations after the constructor.

## 7. Java Memory Model and data races

A data race occurs when two threads access the same variable, at least one access is a write, and those accesses are not ordered by a happens-before relationship.

With a shared `StringBuilder`:

- `append()` and `insert()` write to the mutable state of the builder.
- `length()`, `charAt()`, or `toString()` read that state.
- Without shared synchronization, those accesses can race.

The outcome is not merely two strings concatenated out of order. A reading thread may observe an inconsistent state; the program has no basis to rely on the specific behavior of a given run.

Common mechanisms that establish happens-before include:

| Mechanism | Related synchronization relationship |
| --- | --- |
| `synchronized` | Unlocking a monitor happens-before a subsequent lock on the same monitor |
| `Lock` | A successful unlock happens-before a subsequent successful lock on the same lock |
| `volatile` | A volatile write happens-before a subsequent corresponding volatile read |
| `BlockingQueue` | Actions prior to placing an element happen-before actions after another thread removes/accesses that element |
| `ExecutorService` | Actions prior to submitting a task happen-before actions in the task; task actions happen-before the result retrieved via `Future.get()` |

Choose a synchronization mechanism based on the invariant to protect, not merely on wanting to "make a field visible".

## 8. When a shared builder is truly needed: lock the entire protocol

If multiple threads must write to the same buffer, the builder can be protected by a dedicated lock:

```java
final class SharedReport {
    private final Object lock = new Object();
    private final StringBuilder builder = new StringBuilder();

    void appendLine(String line) {
        synchronized (lock) {
            builder.append(line).append('\n');
        }
    }

    String snapshot() {
        synchronized (lock) {
            return builder.toString();
        }
    }
}
```

Here both writer and reader use the same `lock`. The `snapshot()` method only creates a String when no writer is modifying the builder under that same lock.

Keep the lock private so external code cannot arbitrarily lock on it or cause deadlocks via the same monitor. Do not return the builder directly outward; doing so would let callers modify it without holding the lock.

## 9. Protecting compound operations, not just individual methods

An invariant may require multiple consecutive operations. Locking each individual append separately allows a log line or record to be interleaved by another thread:

```java
// Không bảo vệ toàn bộ bản ghi:
synchronized (lock) {
    builder.append("id=").append(id);
}
synchronized (lock) {
    builder.append(", state=").append(state).append('\n');
}
```

Two separate synchronized blocks allow another thread to write between the two parts. If each record needs to stay contiguous, protect the entire operation:

```java
synchronized (lock) {
    builder.append("id=").append(id);
    builder.append(", state=").append(state).append('\n');
}
```

The lock scope must cover the entire invariant the application wants to maintain. If content is built from external data or may invoke slow code, consider building a local String first and holding the lock only while appending the final result.

## 10. Building locally and writing the result in a short critical section

One way to reduce lock hold time is formatting the content piece separately first:

```java
void appendRecord(long id, String state) {
    String line = new StringBuilder()
        .append("id=").append(id)
        .append(", state=").append(state)
        .toString();

    synchronized (lock) {
        shared.append(line).append('\n');
    }
}
```

The local builder does not need a lock. The critical section only writes an already completed String into the shared builder. This approach reduces lock hold time if building involves significant computation or data processing.

If line order must reflect event order, locking at the append step only orders by when threads acquire the lock. It does not automatically guarantee order by task creation time or by ID. When business order is required, attach a sequence number or use a single consumer sorting by a clear ordering key.

## 11. Do not return mutable references out of the owning class

A class with a shared builder should keep the builder private and only expose operations with clear contracts:

```java
final class MessageBuffer {
    private final StringBuilder builder = new StringBuilder();

    synchronized void append(String part) {
        builder.append(part);
    }

    synchronized String value() {
        return builder.toString();
    }
}
```

Synchronized methods on the same instance use the same monitor. This example protects appending and reading snapshots. Do not provide a method returning `StringBuilder` for callers to manipulate outside the monitor.

If a caller needs a separate buffer to continue editing, return a String snapshot and create a new builder from that String:

```java
String copy = messageBuffer.value();
StringBuilder editable = new StringBuilder(copy);
```

## 12. Risk of the builder escaping via callbacks or lambdas

A local variable is no longer confined if the reference is captured and sent to another thread:

```java
StringBuilder builder = new StringBuilder();

executor.submit(() -> builder.append("worker"));
builder.append("main");
```

The task and the calling thread concurrently modify one builder. The fact that the builder was declared locally does not change the reality that two threads access the same object.

Replace this by creating the builder inside the task:

```java
Future<String> future = executor.submit(() -> {
    StringBuilder local = new StringBuilder();
    local.append("worker");
    return local.toString();
});
```

When passing a builder into a callback, listener, or lambda-accepting API, determine whether the callback runs synchronously or may execute asynchronously. If callback lifetime cannot be controlled, do not pass a mutable builder into it; pass a String snapshot or immutable data.

## 13. Be careful with append(CharSequence) and append(Object)

Builder has overloads taking `CharSequence` and `Object`. Calling append may read the state of the passed object:

- `append(CharSequence)` reads the character sequence content from the source object.
- `append(Object)` creates a representation via `String.valueOf(object)`, which can invoke the object's `toString()`.

If the source object is also mutable and being modified by another thread, appending does not create a synchronized snapshot of the source object. Use immutable input, or obtain a copy under that source object's own synchronization mechanism before appending.

Example with already-snapshotted data:

```java
String stablePart;
synchronized (sourceLock) {
    stablePart = mutableSource.toString();
}

StringBuilder local = new StringBuilder();
local.append(stablePart);
```

Synchronizing the builder does not automatically protect the source object; each mutable object needs its own ownership and synchronization protocol.

## 14. Using ThreadLocal<StringBuilder> selectively

`ThreadLocal` can hold a separate builder for each thread:

```java
private static final ThreadLocal<StringBuilder> LOCAL =
    ThreadLocal.withInitial(StringBuilder::new);

String render(String value) {
    StringBuilder builder = LOCAL.get();
    builder.setLength(0);
    builder.append("value=").append(value);
    return builder.toString();
}
```

This pattern can reuse buffers within a thread, but should not be used by default for every application:

- Thread pools reuse workers; a ThreadLocal value can persist across multiple tasks.
- The builder can retain a large capacity after a task produces unusually long output.
- Request or tenant data may remain in the buffer if reset logic is incomplete.
- If threads live long, ThreadLocal can also retain objects longer than expected.

If using ThreadLocal in a worker pool, always reset content before use and consider `remove()` in `finally` when the lifecycle requires it. If a large buffer needs to be released, resetting length to 0 does not reduce capacity; the ThreadLocal value can be removed or a capacity-limit policy applied.

For most tasks, a local builder is simpler and its lifecycle is easier to control. Only use ThreadLocal after profiling shows reusing builders delivers real benefits.

## 15. Building results in parallel without sharing a builder

If multiple tasks produce multiple result parts, have each task return its own String and join them in a coordinating thread:

```java
List<Future<String>> parts = new ArrayList<>();

for (Input input : inputs) {
    parts.add(executor.submit(() -> {
        StringBuilder local = new StringBuilder();
        local.append(input.id()).append(':').append(input.value());
        return local.toString();
    }));
}

StringBuilder result = new StringBuilder();
for (Future<String> part : parts) {
    result.append(part.get()).append('\n');
}
```

The coordinating thread is the sole owner of the aggregating builder. The Future list preserves submission order; reading Futures in that order keeps results in input order, even if tasks complete in a different order.

If completion order is required, an appropriate completion-collection mechanism is needed. Do not rely on thread scheduling to produce stable output order.

## 16. String.join() and Collectors.joining() for aggregated results

If you only need to join completed strings with a delimiter, there is no need to manage a builder manually:

```java
List<String> values = List.of("A", "B", "C");
String result = String.join(", ", values);
```

With streams:

```java
String result = values.stream()
    .collect(Collectors.joining(", "));
```

Source elements must be read according to the collection/stream's safety contract. `Collectors.joining()` does not make a mutable collection concurrently modified by multiple threads thread-safe. With parallel streams, the standard collector manages accumulation according to the stream contract, while side effects outside the pipeline still need separate design.

## 17. Testing and measuring performance in multithreaded environments

A test that runs once and produces the expected string does not prove a shared builder is safe. Race conditions depend on scheduler timing and may only surface under high load.

When checking a design:

1. Clearly identify which thread owns the builder at every point in time.
2. List every path where a reference escapes local scope.
3. Verify every access to a shared builder goes through the same lock or synchronization mechanism.
4. Check both readers and writers, not just two writers.
5. Check whether snapshots are created inside the same critical section as mutations.
6. Check whether results preserve business order or merely lock-acquisition order.
7. Measure performance with realistic concurrent workloads; do not infer gains solely from thread count.

If a microbenchmark for string concatenation is needed, use an appropriate benchmarking tool such as JMH and separate the costs of creating builders, allocation, converting to String, and lock contention. Do not use manual timing loops as reliable performance evidence.

## 18. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using one static builder for all requests | Requests concurrently modify one buffer | Create a builder per task or synchronize the entire protocol |
| Thinking local variables are always thread-confined | Lambdas/callbacks can capture and run on another thread | Track reference escapes |
| Using a volatile reference to protect append | Only publishes the reference, does not synchronize mutations | Use locks or give each thread its own builder |
| Locking writers only, not readers | toString()/length() can run concurrently with mutations | Protect all accesses with the same lock |
| Locking each append individually | A multi-part record can be interleaved | Lock the entire invariant-forming operation |
| Calling toString() while the builder is being modified | No guaranteed synchronized snapshot | Take snapshot under the same lock or after tasks complete |
| Returning an internal builder to callers | Callers can modify it outside the lock | Keep the builder private, return String |
| Capturing a builder in an executor task | Calling thread and worker modify the same object | Create the builder inside the task |
| Using ThreadLocal without resetting | Content from previous tasks may remain | Reset on each use and manage remove |
| Only resetting length after very large output | Large capacity remains retained | Apply a capacity policy and remove ThreadLocal when needed |
| Relying on scheduler order | Output varies across runs | Use sequence numbers or join in Future order |

## 19. Practice exercises

### Exercise 1: Local builder that becomes shared

```java
StringBuilder builder = new StringBuilder();
executor.submit(() -> builder.append("A"));
builder.append("B");
```

**Question:** Why is the builder no longer thread-confined?

**Answer:** The lambda captures the builder reference and the task may run on a worker while the calling thread also modifies the same object. Create the builder inside the task or pass only immutable Strings.

### Exercise 2: Volatile reference

A field `volatile StringBuilder current` is used to publish a builder. After publication, two threads concurrently call append.

**Question:** Does volatile make append safe?

**Answer:** No. Volatile guarantees visibility/ordering for reading and writing the reference; it does not synchronize the mutable internal state of the builder.

### Exercise 3: Snapshot

One thread calls `toString()` while another thread appends to the same builder without a lock.

**Answer:** There is no atomic snapshot guarantee. Use the same lock for writers and readers or wait until tasks complete before taking the String.

### Exercise 4: Joining results in input order

Ten tasks complete in arbitrary order, yet the report must follow input order.

**Hint:** Keep Futures in submission order and retrieve results in that order; each task uses its own builder and returns a String.

### Exercise 5: ThreadLocal in a pool

A worker processes a request with very large output, then is reused for a small request.

**Question:** Why doesn't `setLength(0)` necessarily free buffer memory?

**Answer:** It clears logical content, but capacity may remain large. A policy is needed to remove or replace the builder when capacity exceeds a threshold; also avoid retaining request data across tasks.

## 20. Rules for applying in modern Java

1. Prefer thread confinement: each task or method owns its own builder.
2. Transfer results across threads using immutable Strings after building finishes.
3. Distinguish safe publication of a reference from thread safety of post-publication mutations.
4. Do not use a volatile reference or AtomicReference as a substitute for locking a mutable builder.
5. If a builder is shared, protect both readers and writers with the same lock; lock the entire invariant to preserve.
6. Do not return internal builder references outside the owning class.
7. Avoid capturing builders in lambdas or callbacks that may execute asynchronously.
8. Use ThreadLocal selectively; reset data, manage capacity, and respect thread pool lifecycles.
9. Use Futures, BlockingQueues, or standard collectors to transfer and join results in a defined order.
10. Test ownership, visibility, and ordering; use proper benchmarks before optimizing.

`StringBuilder` is best suited when a single thread owns the buffer throughout the building process. In multithreaded systems, creating a separate builder per task and exchanging completed Strings usually reduces contention, clarifies ownership, and keeps results predictable. Only share a builder when there is a specific synchronization protocol covering every read and write operation.
