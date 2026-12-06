# Memory Guarantees Provided by Executors, Futures, and Concurrent Collections

## 1. Why Must Concurrency APIs Have Memory Contracts?

When multiple threads exchange data, putting an object into a queue or submitting a task to an executor is not merely passing a reference. The sending thread usually initializes data before sending; the receiving thread needs a guarantee that it will see those changes. If you rely solely on “having called submit” or “having put into the queue” without understanding the memory contract, the program may contain a data race.

The Java Memory Model (JMM) defines the **happens-before** (HB) relationship to determine which writes are guaranteed to be visible to reads in another thread. In addition to monitors, volatile, and thread lifecycle, Java's standard concurrency library also defines specific **memory consistency effects**.

This lesson focuses on three data exchange boundaries:

- **Executor / ExecutorService:** actions before submitting a task have a happens-before relationship with the execution of the task.
- **Future:** actions of the task have a happens-before relationship with actions after retrieving the result via get().
- **Concurrent collections:** actions before placing an element into a concurrent collection have a happens-before relationship with accessing or removing that very element in another thread.

These contracts still apply in modern Java. They help publish data between threads without having to manually add a volatile variable for every field just to pass data across the right API boundary.

After this lesson, you will be able to:

1. Explain the direction of data transfer from the submitting thread to the task and from the task back to the receiving thread.
2. Use Future.get() as a result-retrieval point with visibility guarantees.
3. Use BlockingQueue, ConcurrentMap, and concurrent collections to hand off objects.
4. Distinguish publishing state prior to submission from ongoing modifications after submission.
5. Identify what the APIs do not guarantee, such as atomic snapshots of iterators or thread safety of objects stored in a collection.

## 2. Executor Establishes happens-before When Starting a Task

Executor is an abstraction that accepts a Runnable and decides how to execute it. ExecutorService extends this capability with lifecycle management, returning Future, submitting Callable, and many other coordination operations.

The Executor memory consistency contract states: **actions in a thread prior to submitting a Runnable to an Executor happen-before its execution begins**. Therefore, data set up before calling execute() or submit() can be read by the task under the defined memory relationship.

Example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorPublicationDemo {
    static final class Request {
        int amount;
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Request request = new Request();
            request.amount = 40; // Ghi trước khi gửi task

            executor.execute(() ->
                    System.out.println(request.amount)); // 40
        } finally {
            executor.shutdown();
        }
    }
}
```

The amount field does not need to be declared volatile just for the task to receive the value 40 in this example. Writing request.amount = 40 occurs before execute(), and execute() establishes a happens-before relationship with the task starting execution.

This does not turn Request into an automatically thread-safe object. The contract guarantees that **operations prior to submission** are published to the task. If the submitting thread continues modifying request.amount after submission while the task also reads or modifies that field, the new operations can create a data race and require a separate synchronization mechanism.

### 2.1. Submitting a Callable and Receiving the Result via Future

ExecutorService.submit(Callable<T>) returns a Future<T>. This can be viewed as two-way data transfer:

1. The calling thread sets up inputs and submits; operations before submit happen-before task execution.
2. The task performs the work and produces a result; actions of the task happen-before actions following the corresponding Future.get() in the receiving thread.

Complete example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutorFutureMemoryDemo {
    static final class Request {
        int amount;
    }

    static final class Result {
        int doubled;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Request request = new Request();
            request.amount = 21;

            Result result = new Result();
            Future<?> future = executor.submit(() -> {
                result.doubled = request.amount * 2;
            });

            future.get(); // Chờ task hoàn tất và nhận bảo đảm bộ nhớ
            System.out.println(result.doubled); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example, request.amount is written before submit so the task sees 21. The task writes result.doubled = 42; after future.get() returns normally, the main thread is guaranteed to see that write.

Future.get() is both a waiting/result-retrieval operation and a **documented memory synchronization boundary**. If the task returns an object, the receiving thread can also use the returned result instead of sharing an external mutable variable.

### 2.2. Future Does Not Automatically Make Operations After submit Safe

Consider:

```java
Request request = new Request();
request.amount = 21;

Future<Integer> future = executor.submit(() -> request.amount * 2);
request.amount = 50; // Ghi sau submit, có thể cạnh tranh với task
```

The happens-before relationship from submit only covers operations before submission. Writing request.amount = 50 happens after submit; if the task can read concurrently, nothing in the example automatically orders that subsequent write with the task's read. The result may depend on execution scheduling, and this is a data race if there is no other synchronization.

Apply one of the following approaches:

- Do not modify inputs after submitting; treat them as an immutable snapshot.
- Copy the input data before submitting the task.
- Use immutable objects whose state is fully set in the constructor.
- If updates really are needed while the task is running, synchronize using locks, volatile, atomics, or an appropriate thread-safe protocol.

## 3. Future.get() Publishes Task Actions to the Receiving Thread

Future represents the result of a computation that may complete in the future. The memory contract of Future states: **actions taken by the asynchronous computation happen-before actions following a corresponding Future.get() in another thread**.

This is useful even when the task writes into a result object rather than returning it directly:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureResultDemo {
    static final class Report {
        String status;
        int processed;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Callable<Report> task = () -> {
                Report report = new Report();
                report.status = "completed";
                report.processed = 128;
                return report;
            };

            Future<Report> future = executor.submit(task);
            Report report = future.get();

            System.out.println(report.status);    // completed
            System.out.println(report.processed); // 128
        } finally {
            executor.shutdown();
        }
    }
}
```

The Report object is created and populated in the task; the main thread obtains the reference via get(). There is no need to make each status and processed field volatile just to publish the result along this thread flow.

### 3.1. Distinguishing get, isDone, and shutdown

| Operation | Primary meaning | Use as a result-retrieval point with memory guarantees? |
| --- | --- | --- |
| Future.get() | Waits if needed and retrieves the result or reports an error | **Yes**, per Future's memory consistency effect |
| Future.isDone() | Checks whether the task has completed | Does not replace the result-retrieval contract of get() |
| executor.shutdown() | Stops accepting new tasks, lets submitted tasks continue running | Does not mean all tasks have completed |
| executor.awaitTermination(...) | Waits for the executor to terminate within a timeout | Used to wait for executor lifecycle; when needing a specific task's result, use Future.get() |

Do not write:

```java
if (future.isDone()) {
    // Đọc một biến kết quả chia sẻ mà không có ranh giới đồng bộ khác
}
```

and assume isDone() is equivalent to get() for all memory guarantees. When you need the result and want to rely on Future's contract, call get() and handle InterruptedException, ExecutionException, or CancellationException as appropriate.

### 3.2. Failed or Cancelled Tasks

get() may:

- Return the result when the task completes normally.
- Throw ExecutionException if the computation terminated with an exception.
- Throw CancellationException if the task was cancelled.
- Throw InterruptedException if the waiting thread was interrupted.

Do not ignore these cases and treat the result as valid. If you need to continue using state that the task produced before failing, clearly define the application contract and how the error state is published; do not rely on an arbitrary default value.

### 3.3. Chaining Tasks with Future

If the coordinating thread retrieves the result of task A via get(), and then submits task B, you can reason along the happens-before chain:

```text
Task A ghi dữ liệu
      |
      v
Future A hoàn tất
      |
      v
Coordinator: FutureA.get() trở về
      |
      v
Coordinator submit Task B
      |
      v
Task B bắt đầu

Task A writes
  happens-before FutureA.get() returns
  happens-before submit Task B
  happens-before Task B execution
```

Due to transitivity of happens-before, Task B can observe Task A's operations published through that get() and the subsequent submit. Simply using the same thread pool or guessing that two tasks run on the same worker **is not** a substitute for this synchronization chain.

## 4. Concurrent Collections Publish Elements Between Threads

Concurrent collections in java.util.concurrent are designed for access by multiple threads under their respective contracts. The java.util.concurrent package documentation specifies an important memory consistency effect: **actions in a thread prior to placing an object into any concurrent collection happen-before actions subsequent to the access or removal of that element from the collection in another thread**.

This applies to element exchange scenarios via structures such as:

- BlockingQueue and implementations like ArrayBlockingQueue, LinkedBlockingQueue.
- ConcurrentMap and ConcurrentHashMap.
- ConcurrentLinkedQueue.
- CopyOnWriteArrayList and other concurrent collections.

### 4.1. Producer Initializes Object and Places It in BlockingQueue

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class QueuePublicationDemo {
    static final class Message {
        String payload;
        int priority;
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new LinkedBlockingQueue<>();

        Thread consumer = new Thread(() -> {
            try {
                Message message = queue.take();
                System.out.println(message.payload); // ready
                System.out.println(message.priority); // 5
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();

        Message message = new Message();
        message.payload = "ready";
        message.priority = 5;
        queue.put(message); // Công bố đối tượng sau khi khởi tạo

        consumer.join();
    }
}
```

The assignments to payload and priority take place before queue.put(message). When the consumer takes that very element using take(), the writes before placing it into the queue happen-before actions subsequent to retrieving the element. Thus the consumer sees the initialized state.

There is no need to declare every field in Message as volatile just to pass a snapshot through the queue. This is one of the primary purposes of a concurrent collection's memory consistency effect.

### 4.2. ConcurrentMap Publishes Values via put/get

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MapPublicationDemo {
    static final class Configuration {
        String endpoint;
        int timeoutSeconds;
    }

    public static void main(String[] args) {
        ConcurrentMap<String, Configuration> configs =
                new ConcurrentHashMap<>();

        Configuration config = new Configuration();
        config.endpoint = "https://api.example";
        config.timeoutSeconds = 10;

        configs.put("orders", config);

        Configuration received = configs.get("orders");
        if (received != null) {
            System.out.println(received.endpoint);
            System.out.println(received.timeoutSeconds);
        }
    }
}
```

The initialization operations on config before put are published to another thread accessing the mapping via get. In real applications, put and get may be in two different threads; the example above places them in the same thread to focus on the API structure.

ConcurrentMap also provides atomic operations by contract such as putIfAbsent, replace, remove(key, value), and corresponding update methods. Those operations address the atomicity of mapping updates; memory consistency effects address data publication. These are two related aspects that should not be conflated.

## 5. Publication Boundary: Before Inserting Into vs. After Inserting Into a Collection

The concurrent collection contract is very useful, but its exact scope must be understood. It publishes operations **prior to placing an element into the collection** to the corresponding access/removal operation in another thread.

Example:

```java
Message message = new Message();
message.payload = "initial";
queue.put(message);             // Điểm công bố

message.payload = "changed";    // Ghi sau khi công bố
```

The write "changed" occurs after the put operation. It is not covered by the happens-before relationship arising from the initial insertion of the element. If the consumer reads payload concurrently with the later write, the application needs additional synchronization; otherwise, a data race can occur.

Good design approaches:

1. Fully initialize the object and then put it into the queue/map; after publication, do not modify the object's state.
2. Use immutable objects, final fields, and do not let internal mutable references escape.
3. If post-publication updates are needed, use locks, volatile, atomics, or a dedicated state exchange protocol.
4. If you need to send a new version of configuration, create a new snapshot and replace the mapping instead of silently mutating an object shared by multiple threads.

### 5.1. A Thread-Safe Collection Does Not Make Its Elements Thread-Safe

ConcurrentHashMap protects mapping operations according to its contract. It does not automatically lock all fields of the Configuration object stored as a value. Similarly, BlockingQueue protects transferring elements through the queue, not making every method of the element thread-safe.

For example, if two threads both call:

```java
received.timeoutSeconds++;
```

then the increment is still a read-modify-write on the Configuration object; the queue/map does not automatically protect this operation. Use immutable state, AtomicInteger, or a dedicated lock for the object if concurrent updates are needed.

## 6. Concurrent Collection Iterators Are Not Necessarily Snapshots

Collection thread safety does not mean every observation operation returns an atomic point-in-time snapshot.

- Iterators of many concurrent collections are **weakly consistent**: they may reflect some modifications occurring after the iterator was created, not necessarily all; they do not throw ConcurrentModificationException merely because the collection changes concurrently.
- The iterator of CopyOnWriteArrayList is based on a snapshot of the array at the time the iterator was created; it does not see modifications after that point.
- Iterating over a ConcurrentHashMap is not a full-map snapshot transaction; mappings can change during traversal.

If business logic needs a consistent snapshot of multiple mappings or multiple fields, an appropriate snapshot/synchronization mechanism must be designed. Do not infer atomicity of the entire traversal merely from the collection being called concurrent.

## 7. Combining Executor, Future, and Concurrent Collections

In a task processing system, memory contracts can be chained together:

1. The coordinating thread creates and initializes a task descriptor.
2. The coordinating thread puts the descriptor into a BlockingQueue or submits a task to an executor.
3. A worker takes the descriptor or starts the task; data published before the submission boundary can be observed.
4. The worker processes and returns the result via Future.
5. The coordinating thread calls Future.get() to receive the result after the computation completes.

Combined example:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;

public class PipelineMemoryDemo {
    static final class Job {
        final int input;

        Job(int input) {
            this.input = input;
        }
    }

    static final class Result {
        final int output;

        Result(int output) {
            this.output = output;
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Job> queue = new LinkedBlockingQueue<>();
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Job job = new Job(21);
            queue.put(job);

            Future<Result> future = executor.submit(() -> {
                Job received = queue.take();
                return new Result(received.input * 2);
            });

            Result result = future.get();
            System.out.println(result.output); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

The example uses a queue to illustrate the element publication boundary and Future to retrieve the task result. In real systems, producer and consumer are usually separate threads; managing worker counts, stop signals, timeouts, errors, and task cancellation needs additional design.

Simply chaining multiple concurrent APIs does not automatically make the entire pipeline safe. Each boundary must be understood properly:

- Before put → after taking the corresponding element.
- Before submit → when the task begins execution.
- Inside the task → after the corresponding Future.get().
- Other updates occurring outside these boundaries still require their own synchronization rules.

## 8. Guarantees That Should Not Be Inferred

| False assumption | Actual guarantee |
| --- | --- |
| “Once a task is submitted, all future changes to inputs are published.” | Only operations prior to submit are covered by the executor → task relationship. |
| “Once a task finishes, other threads automatically see every variable the task modified.” | Use Future.get() or another synchronization mechanism with a memory contract to retrieve results. |
| “Just future.isDone() is equivalent to get().” | isDone() checks status; get() has a documented result-retrieval and memory consistency contract. |
| “Calling shutdown() means tasks are finished and data is already readable.” | shutdown() only initiates stopping acceptance of new tasks; it does not replace waiting for specific results. |
| “Putting an object into ConcurrentMap makes all fields of the object thread-safe.” | It publishes state prior to put; subsequent modifications need separate synchronization. |
| “Concurrent collections always return an atomic snapshot when iterating.” | Many iterators are weakly consistent; some types have their own snapshots like CopyOnWriteArrayList. |
| “Two tasks in the same thread pool always see all of each other's writes.” | Rely on submit/get contracts or explicit synchronization mechanisms, not on guessing worker threads. |
| “ConcurrentHashMap turns multi-key operations into a transaction.” | Atomicity is primarily at the operations/mappings specified by the API; multiple operations require an additional protocol. |
| “BlockingQueue only transfers data and has no memory semantics.” | Placing elements and taking elements have documented memory consistency effects. |

## 9. Choosing an API by Data Exchange Pattern

| Need | Suitable API | Memory boundary to remember |
| --- | --- | --- |
| Submit work for an executor to execute | Executor.execute() | Before execute happens-before task begins |
| Submit work and retrieve result | ExecutorService.submit() + Future.get() | Before submit → task; task → after get |
| Exchange elements producer–consumer with optional blocking | BlockingQueue.put/take | Before put → after taking the corresponding element |
| Exchange elements non-blocking | ConcurrentLinkedQueue.offer/poll | Element publication via concurrent collection |
| Store and read mappings concurrently | ConcurrentMap / ConcurrentHashMap | Before putting key/value → after accessing the mapping in another thread |
| Iterate over a list with a snapshot iterator | CopyOnWriteArrayList | Iterator holds a snapshot at creation time |
| Need to mutate state inside an object after publication | Lock, volatile, atomic, or immutable replacement | Initial handoff does not synchronize subsequent writes |

The APIs above are not interchangeable. For example, ConcurrentHashMap suits shared mappings, while BlockingQueue suits passing individual elements between producer and consumer. Future suits retrieving the result of a specific computation.

## 10. Self-Check Exercises

1. Create a request object, set two fields before ExecutorService.submit(), and read them in the task. Explain why the task is guaranteed to see the pre-submit state.
2. Have a task write into a mutable result object. Call Future.get() and then read the result field; identify the happens-before edge between the task and the receiving thread.
3. Compare Future.get() with Future.isDone() and ExecutorService.shutdown(). Which API is used to retrieve results under a memory contract?
4. Use BlockingQueue to pass an initialized message from producer to consumer. Explain why the consumer can read fields written before put.
5. After queue.put(message), the producer continues modifying message.payload. Why does this modification require additional synchronization if the consumer may read concurrently?
6. Store a configuration object in ConcurrentHashMap and read it from another thread. Distinguish the map's publication guarantee from the thread safety of the configuration object itself.
7. Iterate over a ConcurrentHashMap while another thread updates it. Why is the iterator not an atomic snapshot of the entire map?
8. Build the chain task A → Future.get() → submit task B. Use transitivity of happens-before to explain why B sees A's writes published through this chain.

## 11. Rules for Applying in Modern Java Systems

When transferring data between threads, pinpoint the **publication point** and the **reception point**:

- With executors, initialize inputs before submitting.
- With Future, retrieve results using get() and handle errors, cancellation, and interruption completely.
- With concurrent collections, finalize the state to be published before placing the element into the collection.
- After publication, use immutable objects or separate synchronization mechanisms if state must be modified.
- Do not assume concurrent iterators are snapshots, and do not confuse a thread-safe collection with a thread-safe element.

These memory consistency effects are part of the API contract, not details dependent on the JVM happening to run tasks on the same CPU or the same worker thread. Relying on documented contracts makes multi-threaded programs easier to reason about, test, and maintain.

## References

- [Java SE 25 API – Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html) — memory consistency effect from actions prior to submitting a Runnable to when the task begins.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — task submission contract, lifecycle, and memory relationships.
- [Java SE 25 API – Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — memory relationships between asynchronous computation and actions after get().
- [Java SE 25 API – BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — blocking operations, element insertion/removal, and policy against null.
- [Java SE 25 API – ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html) and [ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) — concurrent mapping operations and key/value publication.
- [Java SE 25 API – Package java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency effects of concurrent collections and concurrency utilities.
- [Java Language Specification, Java SE 25 – §17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4) — happens-before and foundational memory rules.
