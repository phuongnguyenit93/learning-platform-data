# Data Visibility Guarantees When Passing Elements Between Threads

## 1. Problem: receiving a reference is not enough for correctness

One thread preparing work and handing it to another thread for processing is a very common pattern:

1. Create a work object.
2. Assign data to its fields.
3. Send the object into a queue.
4. Another thread takes it out and reads the data.

What must be guaranteed is not just that "both threads hold the same reference." The receiver must also observe the state prepared before sending.

In Java concurrency, **visibility** answers the question: is a write in one thread guaranteed to be observed properly by another thread under the memory model rules? Thread A running earlier in wall-clock time does not automatically create all necessary guarantees for thread B.

`BlockingDeque` provides a handoff channel with a clear memory contract. This article focuses on that contract, how to apply it, and its boundaries; it does not rely on CPU cache speculation or locking internals of a particular JVM release.

Examples run on Java 17+. `BlockingDeque` appeared in Java 6 and the usage rules here still apply in modern Java.

## 2. The happens-before contract of BlockingDeque

According to the [BlockingDeque documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html), actions in one thread prior to placing an object into a deque `happen-before` actions subsequent to the access or removal of that element from the deque in another thread.

You can trace it along this path:

```text
Sender thread                        Receiver thread

write data into message
        |
        v
putLast(message)  ---- handoff ----> takeFirst() receives message
                                            |
                                            v
                                     read message data
```

`happens-before` is an ordering relation in the Java Memory Model. It lets you reason about data visibility rather than hoping a write "probably flushed in time." When there are no competing later writes, the receiver can read the state prepared prior to sending.

Three points to keep straight:

- The writes must occur **before the successful insertion** used for handoff.
- The receiver must actually retrieve or access the element through a channel with appropriate guarantees before reading the data.
- Passing via the head or tail determines element ordering; it does not change the nature of the memory guarantee.

The operation does not actually have to block the thread. `putLast` on a deque with space is still a valid handoff. So is `offerLast` returning `true`. Do not confuse "has synchronization semantics" with "must physically wait."

## 3. Complete example: plain fields are still safely handed off

The example intentionally uses non-`volatile`, non-`final` fields to show that the guarantee comes from the handoff path through the deque. After sending, the sender stops modifying the object.

Save as `DequePublicationDemo.java`:

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.LinkedBlockingDeque;

public class DequePublicationDemo {
    static final class Message {
        int id;
        String text;
        int[] values;
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingDeque<Message> inbox = new LinkedBlockingDeque<>(1);

        Thread consumer = new Thread(() -> {
            try {
                Message received = inbox.takeFirst();
                System.out.println("id = " + received.id);
                System.out.println("text = " + received.text);
                System.out.println("sum = "
                        + (received.values[0] + received.values[1]));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        consumer.start();

        // These writes occur AFTER consumer has already been started.
        Message message = new Message();
        message.id = 7;
        message.text = "ready";
        message.values = new int[] {10, 20};

        inbox.putLast(message);

        // After sending: do not modify message or message.values anymore.
        consumer.join();
    }
}
```

Compile and run:

```shell
javac DequePublicationDemo.java
java DequePublicationDemo
```

Stdout on a normal run with no external interrupt:

```text
id = 7
text = ready
sum = 30
```

Analyzing the guarantee path:

1. The `main` thread writes `id`, `text`, the `values` reference, and the array elements.
2. That same thread puts `message` into `inbox`.
3. The `consumer` thread takes that exact object out via `takeFirst`.
4. Subsequent reads observe the prepared state.

The guarantee covers the array element writes in this example, not only the `message.values` reference itself. However, it does not make the array immutable.

Starting `consumer` occurs before the data assignments. Therefore, these assignments cannot be explained by the "writes before `Thread.start()`" rule. The handoff through the deque is what matters in this example.

`join()` at the end only makes the main thread wait for the receiver to finish. There is no need to insert `sleep()` to "wait for data to become visible."

## 4. Reading the guarantee chain transitively

In the [Java Memory Model, JLS §17.4.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5), the `happens-before` relation is transitive. For the example above:

```text
write message.id = 7
    |
    | program order in sender thread
    v
place message into deque
    |
    | deque handoff contract
    v
receiver thread removes message
    |
    | program order in receiver thread
    v
read received.id
```

This chain is how to reason at the program level. You do not need to add `synchronized` around `putLast` and `takeFirst` solely to publish data prepared before sending.

Two limits on the guarantee chain are easy to overlook:

- If a third thread wrote data that the sender never received through proper synchronization, the sender passing a reference through the deque does not fix the earlier defect.
- If the receiver reads the object through another shared variable **before** taking the element from the deque, you cannot use the later removal to retroactively validate the earlier read.

In other words, you must trace the actual path of the data and the true ordering of reads and writes.

## 5. Boundaries: a thread-safe deque does not make objects thread-safe

### 5.1. Does not automatically protect post-send modifications

The snippet below illustrates a bug, not a standalone program:

```java
Message message = new Message();
message.id = 1;
message.text = "ready";

inbox.putLast(message);

// Design flaw: receiver may already be reading the same object.
message.id = 2;
message.text = "changed";
```

Sender and receiver hold references to the same object. The deque does not copy objects. The writes `id = 2` and `text = "changed"` happen after sending, so they are not published by that earlier send.

If the receiver concurrently reads these fields without additional coordination, the program has a **data race**. You cannot assert that the two fields always form a consistent state pair.

Adding `volatile` to each field also does not turn multiple reads/writes into a single compound transaction. If business invariants require two fields to change together, you must design an immutable state replacement or a synchronized region protecting the entire invariant.

### 5.2. Removing does not erase other references

`takeFirst()` detaches the element from the deque. It does not clear the sender's `message` variable, revoke references residing in other caches, or forbid other code from mutating the object.

Thus, "object ownership transfers to the receiver" is an **application discipline**, not a constraint enforced by Java's type system.

If the same object is placed into the deque twice, two consumer threads can take two elements that still point to that single object. Two queue entries do not mean two copies of the data.

### 5.3. Does not automatically guarantee the return direction

After receiving, the processor may compute a result. The sender cannot read an ordinary result field and assume the original `putLast` synchronized the reverse direction too.

A two-way design can use two channels:

```text
Caller thread                         Worker thread

prepare request
requests.putLast(request) ----------> requests.takeFirst()
                                      compute result
responses.takeFirst() <-------------- responses.putLast(result)
read result
```

In this design, sending into `responses` publishes the result data. With multiple concurrent requests, the application also needs correlation IDs or a mechanism to deliver results back to the right caller. Memory guarantees do not solve response routing on their own.

## 6. Three ways to organize data after handoff

| Organization style | Core rule | Best suited when |
| --- | --- | --- |
| Staged ownership transfer | Sender stops modifying after sending; one processor owns it per stage | Large payloads where copying should be avoided and references are controlled |
| Sending immutable data or independent snapshots | Prepared once and shared data cannot be mutated afterward | Messages, requests, events across threads |
| Sharing a continuously mutated object | All parties follow the same synchronization mechanism for subsequent reads/writes | State genuinely needing concurrent updates by multiple threads |

The first style forbids the sender from silently modifying the job afterward. The second requires inspecting nested structures as well, not just the outer wrapper. The third requires explicit rules, such as the same lock guarding all fields belonging to a business invariant.

Do not synchronize on the deque object yourself and assume you have covered all element field accesses. Unless other parties follow that exact locking rule, mutations to the object remain unprotected.

### Immutable-structure snapshot example

A `record` expresses messages cleanly, but does not automatically make nested data immutable. The next example uses `List.copyOf` to avoid retaining the sender's mutable list directly.

Save as `DequeSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.LinkedBlockingDeque;

public class DequeSnapshotDemo {
    record Job(String id, List<String> labels) {
        Job {
            Objects.requireNonNull(id, "id");
            labels = List.copyOf(labels);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingDeque<Job> inbox = new LinkedBlockingDeque<>(1);

        Thread consumer = new Thread(() -> {
            try {
                Job job = inbox.takeFirst();
                System.out.println(job.id() + " -> " + job.labels());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        consumer.start();

        List<String> draftLabels = new ArrayList<>();
        draftLabels.add("draft");

        Job snapshot = new Job("invoice-42", draftLabels);
        inbox.putLast(snapshot);

        // Modifies only the original list, not the list inside snapshot.
        draftLabels.add("approved");

        consumer.join();
    }
}
```

Run with Java 17+:

```shell
javac DequeSnapshotDemo.java
java DequeSnapshotDemo
```

Stdout:

```text
invoice-42 -> [draft]
```

The output does not depend on whether the consumer prints before or after `"approved"` is added. `Job` holds the list from `List.copyOf`, not `draftLabels` directly.

Under the [List.copyOf contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)), the resulting list forbids structural modification and does not reflect later structural changes to the source list. This is not a deep copy of every element.

In the example, elements are immutable `String` instances. If changed to `List<MutableLabel>`, copying the list still holds references to `MutableLabel`; mutating a label can still cause issues. When a deep snapshot is required, you must copy mutable state yourself.

You must also finish creating the snapshot while the producer has valid access to the source data. `List.copyOf` is not a fix for an `ArrayList` being concurrently modified without synchronization by another thread during the copy.

## 7. Which outcomes actually establish a handoff path?

| Situation | What can be concluded? |
| --- | --- |
| `putLast(message)` finishes normally, another thread removes `message` | Handoff path exists from data prepared before insertion to receiver actions after removal |
| `offerLast(message)` returns `true`, receiver removes element | Successful insertion still works for handoff, even without waiting |
| `offerLast(message)` returns `false` | Element was not added by this call; no successful handoff occurred |
| `pollFirst()` returns `null` | No element received; no element data to process |
| `peekFirst()` receives an element | Element is accessible per deque contract, but not removed and no exclusive ownership is created |
| Calling only `size()` or `isEmpty()` then reading another shared variable | Do not use size observation as an arbitrary publication protocol for unrelated variables |

The contract mentions both access and removal, yet for a single job-processing thread, a successful `takeFirst` or `pollFirst` usually expresses handoff more clearly than `peekFirst`. Another thread can still take the element right after you `peek`.

Never write "the queue is non-empty so all shared data is safe." Reasoning must follow the specific object transferred and the writes occurring prior to its publication.

## 8. Verifying correctness without relying on luck

A program with a data race can run thousands of times and still print expected output. Repeated runs are empirical observation only; they do not replace the memory contract.

A more useful verification checklist:

1. Identify which side writes each field.
2. Mark the successful insertion into the deque.
3. Mark where the receiver removes or accesses the element.
4. Check that reads occur after the receipt point.
5. Hunt for any remaining references and any post-send mutations.
6. If there is a response direction, find a separate synchronization path for that direction.

`Thread.sleep()` does not establish a `happens-before` relation for publishing data. Adding delays may hide a bug more often, but it never fixes a broken protocol.

Log statements also alter execution timing. "Enabling logs makes the bug disappear" is a reason to re-examine synchronization, not proof the program is right.

Using a deque properly guarantees data publication at the handoff boundary. It does not automatically guarantee jobs finish on time, in business order across all configurations, or execute exactly once under retries. Those are separate properties requiring their own design.

## 9. Self-check

1. **Are `volatile` fields required on a message that is prepared, sent through the deque, and never modified afterward?** Not solely for this initial publication. The deque handoff path already supplies the necessary relation.
2. **Is it safe for the sender to mutate an array inside the message after `putLast` solely because of the deque?** No. You must stop mutating, copy the data, or synchronize subsequent accesses.
3. **Is `record Job(List<Item> items)` automatically deeply immutable?** No. Fixed reference fields do not mean the list and each `Item` cannot mutate.
4. **Can two elements in the deque reference the same object?** Yes. The queue neither copies nor enforces ownership.
5. **The receiver has finished computing a result field; can the sender immediately read it thanks to the earlier request send?** Not automatically. You need a guarantee path for the return direction, such as sending the result through another deque.
6. **Is seeing no wrong output during test runs enough to prove data visibility is right?** No. You must demonstrate the `happens-before` chain and ensure no competing mutations break the design.
