# The offer, poll, peek Group and Special Results

## 1. Why Do We Need a Group of Operations That Return Special Results?

When working with a double-ended queue (deque), there are situations where an operation cannot be performed yet everything is completely normal:

- The receiver is full and cannot accept more work right now.
- The processor has no element available to take yet.
- Code only wants to inspect the front of the queue and accepts that no data is currently present.

Instead of using an exception every time these states occur, the `offer`, `poll`, `peek` group returns a result so the calling code can actively decide the next step:

- `offer...` returns `boolean`: whether the element was accepted.
- `poll...` returns the removed element, or `null` when empty.
- `peek...` returns the examined element, or `null` when empty; it does not remove the element.

"Special result" here is part of the method contract. It does not mean Java converts every kind of error into `false` or `null`.

The examples in this article use APIs still applicable in modern Java and run on JDK 17 or later. A capacity-bounded deque is used to observe clearly the case where `offer` returns `false`.

## 2. Reading Method Names by Action and Chosen End

A deque supports operations at both ends:

```text
First / front end                         Last / back end
        |                                      |
        v                                      v
      [ A ] ------------ [ B ] ------------ [ C ]
```

Read a method name by splitting it into two parts:

- `offer`: propose adding an element.
- `poll`: take and remove an element.
- `peek`: inspect an element while leaving the data unchanged.
- `First`: select the front end.
- `Last`: select the back end.

This table shows both results and effects:

| Method | When possible | When out of space or empty | Modifies deque? |
| --- | --- | --- | --- |
| `offerFirst(e)` | Inserts at front, returns `true` | Returns `false` if capacity-bounded and no room left | Yes, if inserted |
| `offerLast(e)` | Inserts at back, returns `true` | Returns `false` if capacity-bounded and no room left | Yes, if inserted |
| `pollFirst()` | Returns and removes front element | `null` if empty | Yes, if an element existed |
| `pollLast()` | Returns and removes back element | `null` if empty | Yes, if an element existed |
| `peekFirst()` | Returns front element | `null` if empty | No |
| `peekLast()` | Returns back element | `null` if empty | No |

For calls inherited from `Queue`, `offer(e)` corresponds to `offerLast(e)`, while `poll()` and `peek()` correspond to `pollFirst()` and `peekFirst()`. A name without a suffix does not mean the method chooses an end dynamically depending on the situation. [Deque Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html)

With the sequence A, B, C shown in the diagram:

- `peekFirst()` returns A and the sequence remains A, B, C.
- `pollFirst()` returns A and the sequence has B, C left.
- `pollLast()` returns C and the sequence has A, B left.
- `offerFirst("X")`, if successful, yields X, A, B, C.
- `offerLast("X")`, if successful, yields A, B, C, X.

The lines above are independent scenarios, each starting from the same initial sequence.

## 3. offer: Acceptance Result Is Not Processing Result

### true Means Already Inserted

If `offerLast(job)` returns `true`, the call has added the element at the back according to the implementation's contract. It does not assert that the job has been processed, written to a database, or persisted across program restarts.

You can picture three distinct milestones:

```text
Propose acceptance -> Inside deque -> Taken out -> Business processing
                           ^
                           |
               offer returning true confirms this milestone
```

If the element is a mutable object, adding it to the deque does not automatically copy the entire object. Manage data mutation if multiple parts of the code hold references to it.

### false Means This Proposal Could Not Be Inserted Due to Lack of Capacity

In a bounded deque, for example capacity 2 currently holding A and B, `offerFirst("URGENT")` returns `false`. The element URGENT is not automatically held elsewhere, and the deque does not evict A or B to make room.

Calling code must decide the policy:

- Report rejection to the sender.
- Hold it in another designed mechanism.
- Wait or retry under explicit conditions.
- Discard it if the business logic allows and logs/records it appropriately.

Ignoring the return value can cause the program to drop a request silently. Nor should you spin calling `offer` continuously without a wait interval or bound, as that easily creates a resource-burning loop when the consumer side is slow.

### Not Every Deque Has a Configurable "Full" Threshold

`ArrayDeque` grows in size as needed; its initial capacity argument does not set a maximum capacity. Therefore, `new ArrayDeque<>(2)` does not create a queue that accepts at most two elements.

Conversely, `new LinkedBlockingDeque<>(2)` creates a deque with a fixed capacity of 2. This article chooses that class to illustrate rejection due to fullness. That is a property of the implementation, not something to infer from every variable of type `Deque`. [ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html), [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html)

Being able to grow in size does not mean infinite memory. If the domain needs backlog control, there must be an explicit capacity and admission design instead of relying on not having observed `false` while testing a few elements.

## 4. poll: Taking Data and Expressing the Empty State

`pollFirst()` has two distinct business outcomes:

```text
Has element: returns the element and removes it
Empty:       returns null, nothing to remove
```

Illustrative example inside a method, where `pending` is a `Deque<String>` that does not contain `null`:

```java
String job = pending.pollFirst();
if (job == null) {
    System.out.println("Chua co viec");
} else {
    System.out.println("Xu ly " + job);
}
```

The crucial point is to use the exact value just taken. If you call `pollFirst()` once in the condition and call it again to process, the two calls can take two different elements:

```java
// Incorrect illustration: the element taken in the condition is discarded.
if (pending.pollFirst() != null) {
    String job = pending.pollFirst();
    System.out.println(job);
}
```

If initially there is only one task A, the condition takes A, and the call in the body returns `null`. If there are A and B, the code drops A and processes B. This bug can happen even with a single thread.

### null Only Speaks About the Current Observation or Removal

A `null` result from `poll` is not a declaration that the data source has ended permanently. An empty deque can receive new elements later.

With a local dataset already loaded and no remaining producers, you can loop until empty. But with a concurrent producer, determining "everything is finished" requires an additional termination protocol or system state.

### Removing from the Deque Is Not Completing the Task

After `poll` returns A, A has been removed from the deque. If processing A fails, the deque does not automatically put A back.

Therefore, requirements for retries, saving results, preventing duplicate processing, or crash recovery need their own policy. A non-`null` return from `poll` cannot serve as proof that an external side effect succeeded.

## 5. peek: Observing Without Reserving

`peekFirst()` and `peekLast()` do not remove elements. They fit when you only want to look at the element next in line at one end.

For example, with A and B:

```text
peekFirst() -> A, deque is still [ A, B ]
peekFirst() -> A, deque is still [ A, B ]
pollFirst() -> A, deque has [ B ] left
peekFirst() -> B, deque is still [ B ]
```

If `peek` is placed inside a loop without a data-modifying step or stopping condition, the program can print the same element forever.

Nor should `peek` be used as a reservation operation. When multiple parties access the deque, the element just seen can be taken by another party before your next call.

A sequence like the following consists of two separate steps:

```text
Step 1: examine front with peek
Step 2: remove front with poll
```

There is no general guarantee that step 2 will retrieve the exact object step 1 saw if the deque can be modified in between. If the goal is to obtain an element for processing, take it directly with the appropriate removal operation and use the result of that call.

The difference between "observing" and "consuming" matters more than the fact that both methods return the same type `E`.

## 6. false, null, and Exceptions Are Three Different Kinds of Information

They should not be merged into a single vague concept of "error":

| Result or phenomenon | Meaning in this article's scenarios | How to handle |
| --- | --- | --- |
| `offer...` returns `false` | Bounded deque currently has no room for this insertion | Apply admission policy |
| `poll...` returns `null` | Could not take an element because it is empty | Handle the no-work state |
| `peek...` returns `null` | No element available to examine | Display or proceed per empty state |
| `NullPointerException` when inserting `null` | Input violates the rule of an implementation forbidding `null` | Fix input data or representation |
| Error from processing step after `poll` | Work was taken but processing failed | Apply business failure policy |

### Why Shouldn't You Store null?

`null` is the empty signal in the `poll` and `peek` contracts. If an implementation allows storing `null`, that return value makes it hard to tell apart "no element" and "the element is null".

Do not claim every `Deque` implementation forbids `null`; read the specific class contract. Both classes mentioned in this article, `ArrayDeque` and `LinkedBlockingDeque`, forbid it. For these examples and processing patterns, explicitly assume the deque does not contain `null`.

If the domain needs a special sentinel value, use a meaningful object or status type. "End signal" and "no work yet" should be represented differently.

### The Special-Result Group Does Not Waive Input Preconditions

`offer` expresses only certain failure situations as `false`; it does not replace the entire method contract. Do not write a catch-all block that turns every exception into `false`, because doing so hides the distinction between fullness, invalid input, and programming bugs. [Queue Insertion and Empty-State Rules](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html)

## 7. Complete Program: Observing true, false, and null

The example uses `LinkedBlockingDeque` with capacity 2. Although this class also supports blocking operations, the program uses only the basic methods that do not wait for full or empty conditions to change. It runs on a single thread so stdout is deterministic.

Save the file as `OfferPollPeekDemo.java`:

```java
import java.util.Deque;
import java.util.concurrent.LinkedBlockingDeque;

public class OfferPollPeekDemo {
    public static void main(String[] args) {
        Deque<String> pending = new LinkedBlockingDeque<>(2);

        System.out.println("offerA=" + pending.offerLast("A"));
        System.out.println("offerB=" + pending.offerLast("B"));
        System.out.println("offerUrgent=" + pending.offerFirst("URGENT"));
        System.out.println("afterRejectedOffer=" + pending.size());

        System.out.println("peekFirst=" + pending.peekFirst());
        System.out.println("peekLast=" + pending.peekLast());
        System.out.println("afterPeek=" + pending.size());

        System.out.println("pollFirst=" + pending.pollFirst());
        System.out.println("pollLast=" + pending.pollLast());
        System.out.println("peekEmpty=" + pending.peekFirst());
        System.out.println("pollEmpty=" + pending.pollLast());

        System.out.println("offerC=" + pending.offerFirst("C"));
        System.out.println("peekC=" + pending.peekFirst());
        System.out.println("pollC=" + pending.pollFirst());

        try {
            pending.offerLast(null);
        } catch (NullPointerException e) {
            System.out.println("offerNull=" + e.getClass().getSimpleName());
        }
    }
}
```

Run with JDK 17 or later:

```shell
javac --release 17 OfferPollPeekDemo.java
java OfferPollPeekDemo
```

Stdout:

```text
offerA=true
offerB=true
offerUrgent=false
afterRejectedOffer=2
peekFirst=A
peekLast=B
afterPeek=2
pollFirst=A
pollLast=B
peekEmpty=null
pollEmpty=null
offerC=true
peekC=C
pollC=C
offerNull=NullPointerException
```

### Tracing State to Understand the Output

| After step | Contents from First to Last |
| --- | --- |
| Create deque | Empty |
| `offerLast("A")` | A |
| `offerLast("B")` | A, B |
| `offerFirst("URGENT")` returns `false` | A, B |
| Two `peek` calls | A, B |
| `pollFirst()` | B |
| `pollLast()` | Empty |
| Two calls on empty deque | Empty |
| `offerFirst("C")` | C |
| `peekFirst()` | C |
| `pollFirst()` | Empty |
| Attempting to insert `null` throws exception | Empty |

Three points to verify by reading both stdout and state:

1. URGENT is not accepted; calling `offerFirst` does not bypass capacity.
2. Two `peek` calls do not reduce size.
3. The exception on `null` insertion is completely different from `false` due to being full.

Catching `NullPointerException` in the example is solely to observe the rule. In application code, prevent invalid values before calling instead of using this exception as a normal control-flow branch.

## 8. Distinguishing from Exception-Throwing Methods

Corresponding names help express the algorithm's expectations:

| Need | Special-result form | Exception-throwing form |
| --- | --- | --- |
| Insert at front when it may be full | `offerFirst(e)` | `addFirst(e)` |
| Insert at back when it may be full | `offerLast(e)` | `addLast(e)` |
| Remove from front when it may be empty | `pollFirst()` | `removeFirst()` |
| Remove from back when it may be empty | `pollLast()` | `removeLast()` |
| Examine front when it may be empty | `peekFirst()` | `getFirst()` |
| Examine back when it may be empty | `peekLast()` | `getLast()` |

When empty, the `remove...` and `get...` forms in the table throw `NoSuchElementException`. On a full `LinkedBlockingDeque`, `addFirst` or `addLast` throws `IllegalStateException` instead of returning `false`.

Choose `poll` when empty is a state to handle normally. Choose `remove` if the algorithm's invariant requires an element to exist and you want an error reported when that invariant is broken.

Both approaches still require proper semantics. Using `poll` and immediately invoking a method on the result without checking `null` merely shifts the failure to the next line; it does not make the algorithm safer.

Likewise, ignoring `false` from `offer` can be more dangerous than an explicit exception, because the sender assumes the task was accepted.

## 9. Do Not Confuse Basic Methods with Blocking Methods

A class in the `BlockingDeque` family can provide several forms of operations:

- Basic forms such as `offerFirst(e)` and `pollFirst()` report results without waiting for space or an element to appear.
- Forms such as `putFirst` and `takeFirst` can wait for the condition.
- Timed forms can wait at most up to the supplied timeout.

These are separate contracts. The word "Blocking" in the class name does not make every `poll` or `offer` call wait automatically. "Not waiting for a condition" is also not a guarantee that the code is lock-free or has fixed runtime. [BlockingDeque Operation Groups](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html)

This article does not use blocking operations because the goal is to see the special return values clearly. If a system needs to wait for new work, timeouts, cancellation, or thread shutdown, design that protocol rather than calling `poll` continuously in a busy loop.

## 10. Usage Patterns and Limits to Remember

### Take Once and Check That Exact Result

This pattern avoids losing an element by calling twice:

```java
// Illustration: pending does not contain null.
String job = pending.pollFirst();
if (job != null) {
    process(job);
}
```

`process` here stands for the application's processing step, not a standard Java method. The snippet is a usage pattern, not a standalone program.

### Consuming Pre-Loaded Data on One Thread

```java
// Illustration: no concurrent producer adding items; pending does not contain null.
String job;
while ((job = pending.pollFirst()) != null) {
    process(job);
}
```

The condition "no concurrent producer adding items" makes empty a termination signal for this batch of data. Do not blindly apply that reasoning to a continuous source of new work.

### Use the Result of offer Instead of Checking Size Before Inserting

If multiple parties insert concurrently, a check for "is there room" may no longer hold by the time insertion occurs. Use the return value of the insertion operation itself on a suitable concurrent implementation.

Having each individual call be safe on a concurrent implementation does not turn arbitrary sequences of operations into a transaction. `peek` then `poll`, or checking size then `offer`, remain separate steps.

For `ArrayDeque`, sharing across threads must first be addressed directly; you cannot merely change the loop and consider the object thread-safe.

## 11. Self-Check with Boundary Cases

### Case 1: Full and Then Insert at Front

A deque with capacity 1 currently contains A. Call `offerFirst("B")`.

The result is `false`, and the contents remain A. There is no automatic eviction of the back element to accept B.

### Case 2: Examine Twice and Then Remove

A deque contains A, B. Call `peekLast()`, `peekLast()`, `pollLast()` in sequence.

All three return B, but only the last call modifies the deque. Afterward the deque has A left.

### Case 3: Empty and Then Replenished

The deque is empty, so `pollFirst()` returns `null`. Later another step inserts C successfully.

The next `pollFirst()` can return C. The earlier `null` result only reflected the state at that previous call, without locking the deque in an empty state.

### Case 4: Ignoring the Acceptance Result

A function reports "request accepted" immediately after `pending.offerLast(request)` without reading its return value.

Fix the design to report accepted only when the call returns `true`; on `false`, execute the rejection branch or defined policy. Also distinguish "accepted into memory" from "processing completed".

### Case 5: Losing Work After Removal

`pollFirst()` returns A, and then `process(A)` fails.

A is no longer in the deque. You must decide how to record the failure and retry, instead of assuming a non-`null` result guaranteed success.

When reading or writing code, always identify three things: **does the operation mutate the deque, what does the special value mean, and what must happen next with that result**. That is the basis for using `offer`, `poll`, `peek` properly both with data present and at boundary states.
