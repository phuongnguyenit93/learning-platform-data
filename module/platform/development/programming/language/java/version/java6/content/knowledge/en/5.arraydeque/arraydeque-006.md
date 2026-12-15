# Why ArrayDeque Is Not Thread-Safe When Shared Across Multiple Threads

## 1. From a double-ended queue to shared mutable state

`ArrayDeque<E>` is an array-backed double-ended queue: elements can be added, retrieved, or removed at the head and tail. It is well suited as a queue or stack within a single thread. Problems arise when multiple threads hold references to **a single mutable deque object**.

Thread safety means that concurrent operations preserve the data structure's contract and required visibility guarantees. `ArrayDeque` does not provide this itself. The Java documentation explicitly states that external synchronization is required when shared across threads. This remains a current characteristic, not a limitation specific to Java 6. See the [Java 21 ArrayDeque contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayDeque.html).

Real-world example: two request-handling threads concurrently add jobs to a deque while a worker thread removes jobs. If every `addLast` and `pollFirst` call is assumed to be self-protected, the program is relying on a guarantee that this class does not have.

## 2. A single method call involves multiple steps

In the OpenJDK 21 implementation, the deque maintains an element array along with head and tail indices. Adding or removing requires coordinating index reads, array slot accesses, and position updates. When increasing capacity, it must also replace the array and rearrange data. These steps are not enclosed by an internal lock. Details may change across JDK releases; do not rely on field names or growth formulas when writing application code. See the [OpenJDK 21 ArrayDeque source](https://raw.githubusercontent.com/openjdk/jdk21u/master/src/java.base/share/classes/java/util/ArrayDeque.java).

To see why, imagine a simple circular queue appending an element in three steps:

1. Read the tail position.
2. Write the element into the slot at that position.
3. Advance the tail position to the next slot.

This is an **explanatory model**, not source code to implement your own deque and not a description of every possible JVM interleaving.

| Time | Thread A adds X | Thread B adds Y |
| --- | --- | --- |
| 1 | Reads tail position as 5 | |
| 2 | | Also reads tail position as 5 |
| 3 | Writes X into slot 5 | |
| 4 | | Writes Y into slot 5 |
| 5 | Updates tail position to 6 | |
| 6 | | Updates tail position to 6 |

The two insertions raced for the same slot. The model shows why **a single assignment may be atomic while the overall algorithm remains non-atomic**. Do not infer that every real `ArrayDeque` run loses exactly one element as shown in this table.

For an application, the question to ask is: "Who protects all relevant state while an operation is underway?" If the answer is "no mechanism," the fact that methods are short or usually run very fast does not make them safe.

## 3. Two distinct problems: operation interleaving and data visibility

### Operation interleaving

A race condition arises when the outcome depends on uncontrolled interleaving between threads. Both threads can make decisions based on stale state before writing their results.

In particular, having one thread add at the tail and one thread remove at the head **is still not enough to conclude safety**. They both operate on a single structure with internal invariants; empty states or capacity resizing cannot be resolved merely by arguing "different ends mean different data."

### Data visibility and the happens-before relationship

The Java Memory Model uses the `happens-before` relationship to define ordering and visibility of actions across threads. Exiting a `synchronized` block establishes this relationship with a subsequent acquisition of **the same lock**. Calling `Thread.start()` and waiting for a thread to finish via `join()` also carry corresponding data-publication guarantees. See [JLS, Chapter 17](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4.5).

Without an appropriate synchronization protocol, a reading thread lacks the required guarantee to observe another thread's changes as the algorithm demands. "The other thread must have finished writing long ago" is not a synchronization relationship.

The following approaches do not fix the problem on their own:

- `final Deque<Integer> q = new ArrayDeque<>();` prevents reassigning the variable `q`; it does not lock mutations to the deque.
- Declaring the reference `volatile` does not turn mutations to the object it points to into locked operations.
- `Thread.sleep(...)` is not a substitute for a synchronization protocol.
- Locking only the writer while readers call `size()`, `peekFirst()`, or iterate directly does not form a unified protocol.
- Two threads using two different lock objects do not exclude each other.

`volatile` can be part of a sound data-publication design, yet does not turn a read-modify-write sequence into an atomic operation. The guarantees of `start`, `join`, `volatile`, and locks are summarized in [java.util.concurrent: Memory Consistency Properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html).

## 4. Check-then-act: an application-level bug

The snippet below is **unsafe without protection**, assuming `q` is a shared deque:

```java
if (!q.isEmpty()) {
    Integer item = q.removeFirst();
    // Xu ly item.
}
```

Right after thread A checks "not empty," thread B can remove the last element. When A calls `removeFirst()`, the condition it just checked no longer holds.

When using a data structure that supports concurrent access, it is usually better to use a "retrieve or return empty" operation:

```java
Integer item = concurrentDeque.pollFirst();
if (item != null) {
    // Xu ly item.
}
```

However, **changing `removeFirst()` to `pollFirst()` on an unsynchronized ArrayDeque does not make it thread-safe**. Changing the method only changes how the empty case is represented. To share `ArrayDeque`, you still need a lock; to use a concurrent deque, you must choose a suitable implementation.

Furthermore, `null` from `pollFirst()` only indicates that no element was retrieved at the moment of the operation. It does not prove producer threads have finished or will add no more work. Work-termination signaling is a separate requirement.

## 5. Approach 1: keep the deque confined to one thread

If each task only needs a stack for tree traversal, expression parsing, or local work tracking, create a separate deque inside that task. Multiple threads can concurrently use **distinct ArrayDeque instances** without sharing deque state.

A local variable does not automatically guarantee confinement: passing the deque to an asynchronous task or storing it somewhere other threads can reach lets the object escape local scope. You must track the object and access rights, not merely where the variable is declared.

Another pattern is building a deque, safely publishing it to reader threads, and then **never modifying it again**. In that case, ensure no write paths remain and that element objects are also handled safely. If the requirement is truly read-only data, consider an immutable representation to prevent accidental modification later.

## 6. Approach 2: one lock protecting every access path

When `ArrayDeque` truly must be shared, you can encapsulate it inside a class that owns a private lock. Every insertion, removal, read, size check, and copy must follow the same protocol. Never expose the raw deque or its iterator outside.

The complete example below runs on Java 17+. Two threads add numbers from 1 to 2,000. The main thread waits for them to finish, then drains all numbers to verify count and sum. The program assumes no particular interleaving order between the two threads.

File `LockedArrayDequeDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;

public class LockedArrayDequeDemo {
    private static final class LockedDeque {
        private final Object lock = new Object();
        private final Deque<Integer> deque = new ArrayDeque<>();

        void addLast(int value) {
            synchronized (lock) {
                deque.addLast(value);
            }
        }

        Integer pollFirst() {
            synchronized (lock) {
                return deque.pollFirst();
            }
        }

        int size() {
            synchronized (lock) {
                return deque.size();
            }
        }
    }

    private static void addRange(LockedDeque deque, int first, int last) {
        for (int i = first; i <= last; i++) {
            deque.addLast(i);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        LockedDeque deque = new LockedDeque();

        Thread a = new Thread(() -> addRange(deque, 1, 1000));
        Thread b = new Thread(() -> addRange(deque, 1001, 2000));

        a.start();
        b.start();
        a.join();
        b.join();

        int count = 0;
        long sum = 0;
        Integer value;
        while ((value = deque.pollFirst()) != null) {
            count++;
            sum += value;
        }

        System.out.println("count=" + count);
        System.out.println("sum=" + sum);
        System.out.println("remaining=" + deque.size());
    }
}
```

Compile and run:

```shell
javac --release 17 LockedArrayDequeDemo.java
java LockedArrayDequeDemo
```

Output:

```text
count=2000
sum=2001000
remaining=0
```

The lock protects both writer threads while they run. `join()` tells the main thread that the production phase has finished before draining all data. Simply adding `join()` to an unlocked writer version would not fix updates that already raced earlier.

The example uses immutable `Integer` values. If elements are objects with mutable state, a lock protecting the deque does not automatically protect external modifications to those objects.

If a rule requires multiple operations, such as "add only when count is below a limit," put **both the check and the addition** under a single lock acquisition. Two separate methods that each acquire the lock, when called sequentially from outside, still allow another thread to interleave between them.

Do not hold the lock while performing slow work or calling uncontrolled external code. Typically, retrieve the element while holding the lock and process it after releasing the lock.

## 7. Iterating the deque also falls under protection scope

`ConcurrentModificationException` is not a locking tool. `ArrayDeque`'s iterator detects changes on a best-effort basis; the absence of an exception does not prove the program is safe. Do not catch the exception and retry as a synchronization mechanism. See [ArrayDeque iterator rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ArrayDeque.html).

There are two design options for a lock-protected deque:

- Hold the same lock throughout creating and using the iterator. Other mutation paths must use that same lock too.
- Hold the lock to copy data into a separate list, release the lock, and then process the copy.

The copying approach reduces lock hold time if processing is slow. A structural copy usually copies only element references; it does not make element objects immutable.

In particular, obtaining an iterator under the lock and returning it to a caller to use after the lock is released does not protect the traversal.

## 8. Approach 3: choose a deque designed for concurrent access

| Requirement | Usually suitable choice |
| --- | --- |
| Stack/queue private to a single task | `ArrayDeque` |
| Need to coordinate a deque with multi-step rules under one lock | Wrapper around `ArrayDeque` with a private lock |
| Multiple threads adding/removing without waiting for elements | `ConcurrentLinkedDeque` |
| Consumers need to wait for work or producers need to wait for space | `LinkedBlockingDeque`, typically with an explicit capacity |

### ConcurrentLinkedDeque

This class supports concurrent insertion, removal, and access. Its iterators are weakly consistent: they can traverse while the deque changes, rather than providing a fixed snapshot. `size()` requires traversal and may not reflect a steady count when concurrent modifications occur. Bulk operations are not guaranteed atomic as a transaction. See [ConcurrentLinkedDeque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html).

Code illustrating usage, not a standalone program:

```java
Deque<String> jobs = new java.util.concurrent.ConcurrentLinkedDeque<>();
jobs.addLast("job-A");

String job = jobs.pollFirst();
if (job != null) {
    // Xu ly cong viec da lay duoc.
}
```

Do not use `size() < limit` followed by `addLast(...)` to enforce a hard bound on this deque. Even though individual operations support concurrent access, the application's decision sequence still requires its own coordination mechanism.

### LinkedBlockingDeque

For example, `new LinkedBlockingDeque<String>(100)` creates a deque with capacity 100. `putLast(...)` can wait for space; `takeFirst()` can wait for an element. Waiting operations can be interrupted with `InterruptedException`; the application must have a policy for handling interrupts and work termination. See [BlockingDeque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

An explicit capacity is useful when you need to cap pending work. The no-capacity constructor of `LinkedBlockingDeque` uses `Integer.MAX_VALUE`, not a small practical limit suited to every application. See [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

Changing the data structure handles the structural concurrency contract. It does not decide business ordering, how many tasks must run, termination signaling, or failure recovery on behalf of the application.

## 9. Self-check on design

Before using a deque in multi-threaded code, answer:

1. Which threads can hold a reference to the same deque?
2. Who has permission to mutate it, and do read paths use the same protocol?
3. Does the business rule involve a single operation or multiple operations that must be atomic?
4. If `null` is returned, does it mean work is temporarily empty or the entire system is done?
5. Can the iterator or element objects escape outside the protected boundary?

Exercise: in the locked example, replace `LockedDeque` with a concurrent deque while keeping the number-range split and waiting for both threads to finish. Explain why per-call locking around individual add/remove calls can be dropped, yet you still need to know that the production phase has finished before concluding all data has been drained.

Do not use a single "correct output" run of an unsynchronized version as evidence. Race bugs depend on scheduling; a test that fails to observe a bug does not add guarantees missing from the contract and design.
