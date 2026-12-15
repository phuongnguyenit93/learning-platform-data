# The Exception-Throwing Group of Deque Operations

## 1. Why Does Deque Have a Group of Operations That Report Failure via Exceptions?

When inserting, removing, or examining elements at either end of a deque, certain states prevent the operation from succeeding:

- Trying to insert into a capacity-bounded deque when it is already full.
- Trying to remove or examine the front/back element when the deque is empty.

`Deque` provides a group of methods that report those states by throwing exceptions. This approach fits when the caller requires the operation to succeed and inability to perform it must be handled explicitly as an error condition.

The counterpart group (`offer`, `poll`, `peek`) returns `false`/`null` for certain normal states. Switching groups does not change the meaning of the two ends of the deque; it changes **how inability to satisfy the operation is reported**. See [Deque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html).

Do not interpret "exception-throwing group" as meaning these methods always throw errors. When conditions are valid, they perform the operation and return normally.

## 2. Six Core Methods and Their Exception Conditions

| Purpose | At the front of deque | At the back of deque | State to watch for |
| --- | --- | --- | --- |
| Insert element | `addFirst(e)` | `addLast(e)` | Out of space on a capacity-bounded implementation |
| Remove and return element | `removeFirst()` | `removeLast()` | Empty deque |
| Examine without removing element | `getFirst()` | `getLast()` | Empty deque |

Primary reporting behavior:

- `addFirst/addLast`: throw `IllegalStateException` if unable to insert due to lack of capacity.
- `removeFirst/removeLast`: throw `NoSuchElementException` when there is no element to remove.
- `getFirst/getLast`: also throw `NoSuchElementException` when there is no element to examine.

Return types also differ:

```text
addFirst/addLast    → void
removeFirst/Last    → removed element
getFirst/Last       → element currently at front/back, deque unchanged
```

Do not write `if (deque.addLast(value))`, because `addLast` does not return a `boolean`. If you need a `true`/`false` indication of whether insertion succeeded immediately, pick the corresponding `offer` method and check its return value.

## 3. Distinguishing Full, Empty, and Invalid Elements

Three distinct situations should not be lumped together:

| Cause | Example | How to handle |
| --- | --- | --- |
| Capacity state | Inserting into a deque bounded to 2 elements when 2 are already present | Free space, reject the request, or pick a different wait/retry policy |
| No element present | Calling `removeFirst` on an empty deque | Check the algorithm's assumption or use `poll` if empty is a normal case |
| Element violates contract | Inserting `null` into `ArrayDeque` | Fix/validate input data; waiting for space will not solve it |

`NoSuchElementException` indicates the requested element does not exist; for the front/back methods here, that means an empty deque. See [NoSuchElementException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/NoSuchElementException.html).

`IllegalStateException` indicates an unsuitable state for the operation; for inserting into a full deque, the issue is no remaining space at call time. It does not mean the deque object is permanently broken. See [IllegalStateException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IllegalStateException.html).

Beyond the primary states, insertion methods may also reject elements according to the implementation's contract. Therefore always read the `Throws` section rather than learning a single exception type and catching all errors as if they share the same cause.

Do not infer the cause of an error from an exception's text message. The exception type and API contract are the basis for handling; messages can vary by implementation or JDK release.

## 4. Choosing the Right Implementation to Observe the Full Case

`ArrayDeque` has no user-configured fixed capacity limit. When needed, it grows capacity to hold more elements as resources permit.

Therefore:

```java
Deque<String> deque = new ArrayDeque<>(2);
```

does not mean at most 2 elements can be inserted. This snippet needs the appropriate imports and only illustrates the constructor's meaning. Do not use it to build a test expecting "the third insertion must throw IllegalStateException".

`ArrayDeque` also forbids `null` and is not inherently safe when modified concurrently by multiple threads. See [ArrayDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html).

To get an explicit bound in this article, use:

```java
Deque<String> jobs = new LinkedBlockingDeque<>(2);
```

`LinkedBlockingDeque` accepts a capacity bound through its constructor. Even though the class name contains "Blocking", `addFirst/addLast` are still immediate operations that report an error when full; they do not automatically wait for space to become available. See [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

If waiting is required, you must choose `put` or timed `offer` operations on the `BlockingDeque` API. That is a different policy from the method group covered here.

## 5. Complete Demonstration Program

The single-threaded example below creates a full state, examines/removes elements, restores insertion availability, and then triggers the empty and `null` cases.

The `expect()` helper is a verification tool for this article: it only prints output when the exception type matches what is expected; if no exception occurs or a different error occurs, the check fails. It is not a pattern for catching `RuntimeException` broadly to hide bugs in business logic.

Save as `DequeExceptionDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.NoSuchElementException;
import java.util.concurrent.LinkedBlockingDeque;

public class DequeExceptionDemo {
    static void expect(String label,
                       Class<? extends RuntimeException> expected,
                       Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected " + expected.getSimpleName());
        } catch (RuntimeException ex) {
            if (!expected.isInstance(ex)) {
                throw ex;
            }
            System.out.println(label + "=" + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        Deque<String> jobs = new LinkedBlockingDeque<>(2);
        jobs.addLast("A");
        jobs.addFirst("B");
        System.out.println("full=" + jobs);

        expect("addFirst(full)", IllegalStateException.class,
                () -> jobs.addFirst("X"));
        expect("addLast(full)", IllegalStateException.class,
                () -> jobs.addLast("Y"));
        System.out.println("afterRejected=" + jobs);

        System.out.println("getFirst=" + jobs.getFirst());
        System.out.println("sizeAfterGet=" + jobs.size());
        System.out.println("removedLast=" + jobs.removeLast());
        jobs.addLast("C");
        System.out.println("afterRecovery=" + jobs);
        System.out.println("takeFirst=" + jobs.removeFirst());
        System.out.println("takeLast=" + jobs.removeLast());

        expect("removeFirst(empty)", NoSuchElementException.class,
                () -> { jobs.removeFirst(); });
        expect("removeLast(empty)", NoSuchElementException.class,
                () -> { jobs.removeLast(); });
        expect("getFirst(empty)", NoSuchElementException.class,
                () -> { jobs.getFirst(); });
        expect("getLast(empty)", NoSuchElementException.class,
                () -> { jobs.getLast(); });

        Deque<String> local = new ArrayDeque<>();
        expect("nullInsert", NullPointerException.class,
                () -> local.addFirst(null));
        System.out.println("removeMissingValue=" + local.remove("missing"));
    }
}
```

Compile and run with JDK 17+:

```shell
javac --release 17 -encoding UTF-8 DequeExceptionDemo.java
java DequeExceptionDemo
```

Expected output, matched against the operations and API contracts:

```text
full=[B, A]
addFirst(full)=IllegalStateException
addLast(full)=IllegalStateException
afterRejected=[B, A]
getFirst=B
sizeAfterGet=2
removedLast=A
afterRecovery=[B, C]
takeFirst=B
takeLast=C
removeFirst(empty)=NoSuchElementException
removeLast(empty)=NoSuchElementException
getFirst(empty)=NoSuchElementException
getLast(empty)=NoSuchElementException
nullInsert=NullPointerException
removeMissingValue=false
```

Do not assert exact stack trace messages in tests. The program prints only the exception class names for intentionally triggered cases.

## 6. Reading State Transitions in the Example

### Insertion Rejected When Full

After two insertions:

```text
addLast(A)  → [A]
addFirst(B) → [B, A]
```

Capacity is 2. Both insertion requests X/Y have no room and are rejected. They do not push A/B out and do not overwrite older elements.

Thus, `afterRejected=[B, A]`. If an application wants "when full, drop the oldest element", that must be written as a dedicated policy, not assumed as default `add` behavior.

### Examining Does Not Lose Elements

`getFirst()` returns B, yet the element count remains 2. Examining does not free space for the next insertion.

Do not use `getFirst` when the goal is to take a task off the queue. Without removing it, a loop can repeatedly process the same front element.

### Making Space and Inserting Again

`removeLast()` returns A and leaves the state `[B]`. Then `addLast(C)` succeeds, yielding `[B, C]`.

This demonstrates that an `IllegalStateException` from being full does not break future use of the deque. The relevant condition needs to change, rather than immediately retrying the same operation in a busy loop.

### Draining Everything and Then Examining/Removing Again

`removeFirst()` takes B; `removeLast()` takes C. The deque is empty, so all four `remove`/`get` operations at both ends lack an element and throw `NoSuchElementException`.

`getFirst()` and `removeFirst()` have different effects on success, yet both require a front element to exist.

## 7. Short Names and Overloads: Read the Full Signature

Several other names also belong to the exception-throwing style:

| Method | Equivalent | Case to remember |
| --- | --- | --- |
| `add(e)` | Back insertion (`add` form) | Throws on full instead of returning `false` |
| `push(e)` | `addFirst(e)` | Fails per `add` contract when no space |
| `remove()` | `removeFirst()` | Empty throws `NoSuchElementException` |
| `pop()` | `removeFirst()` | Empty stack throws `NoSuchElementException` |
| `element()` | `getFirst()` | Front inspection only; empty throws `NoSuchElementException` |

However:

```java
deque.remove("missing");
```

is the overload that takes a value, not the front-removing `remove()`. It searches for and deletes a single occurrence and returns a `boolean` indicating whether removal occurred. A nonexistent value in the example's `ArrayDeque` produces `false`, not `NoSuchElementException`.

With `Deque<Integer>`, `remove(1)` also searches for the matching value, not deleting the element at index 1 like a `List` overload. `Deque` does not provide index-based access like `List`.

Therefore, do not invent a rule that "every method named `remove` throws when not found". Check the signature, return type, and documentation for the exact overload.

## 8. When Should You Choose This Group?

The exception-throwing group communicates intent well when the algorithm already relies on a solid assumption:

- A processing step must have an element.
- A structure is managed such that becoming full is an anomaly to report.
- An operation is part of a "succeed or fail explicitly" contract, where silently ignoring a `false` return value is undesirable.

However, if empty or full is a normal, frequent state, the special-value methods usually express the logic more directly:

```java
String next = deque.pollFirst();
if (next == null) {
    // No element yet; handle per application policy.
} else {
    // Process next.
}
```

This is an integration snippet requiring a deque variable and protection suited to the environment. Do not leave comments in place of an actual policy in production code.

If you choose `add` but then catch `IllegalStateException` and ignore it completely, the application can lose work silently. You must decide whether to reject, store elsewhere, wait with a bound, or report failure to the caller.

Do not use exceptions inside an infinite high-speed polling loop when no condition is changing.

## 9. Exceptions Do Not Replace Thread Synchronization

The following snippet does not guarantee `remove` will succeed if another consumer can interleave:

```java
if (!deque.isEmpty()) {
    String job = deque.removeFirst();
}
```

Scenario:

```text
Thread 1 sees deque is not empty
Thread 2 removes the last element
Thread 1 calls removeFirst → no element left
```

Even with a concurrent implementation, two separate calls `isEmpty()` and `removeFirst()` do not automatically become an atomic check-and-remove operation.

When "no element left at removal time" is normal, a single `poll` call may express it better. When waiting is needed, use an appropriate waiting operation. If a larger sequence of mutations needs protection, a mechanism covering the entire sequence is required.

With an unprotected `ArrayDeque`, there is not only the risk of an exception: concurrent access can violate the implementation's contract altogether. Catching `NoSuchElementException` does not make the structure thread-safe.

## 10. Test Cases and Common Mistakes

| Test case | What to verify |
| --- | --- |
| `addFirst` on a deque with space | New element is at the front |
| `addLast` on a deque with space | New element is at the back |
| Inserting into a full bounded deque | Correct capacity-error type; older elements are not evicted |
| `getFirst/getLast` when data exists | Returns the right element; size unchanged |
| `removeFirst/removeLast` when data exists | Returns and removes the right element |
| All four `get/remove` operations on empty deque | `NoSuchElementException` |
| Inserting `null` into `ArrayDeque` | `NullPointerException`, not interpreted as full |
| Removing an element and inserting again | Can resume once space is freed |
| `remove(value)` with missing value | Result matches overload; not confused with `remove()` |
| Multiple consumers removing concurrently | Do not rely on an earlier `isEmpty` check |

Mistakes to avoid:

- Catching `Exception` and reporting "queue is full" for `null` errors or programming bugs too.
- Using `ArrayDeque(n)` as a deque bounded to `n` elements.
- Thinking `add` methods will wait like `put` merely because the object is a `LinkedBlockingDeque`.
- Calling `get` in a processing loop without ever removing elements.
- Hardcoding exact exception message strings as a contract across all JDKs.
- Seeing an insertion failure and deleting older data without an explicit policy.
- Assuming multiple `add` calls form an all-or-nothing transaction; application-level sequences need their own contract.

Exercises:

1. In the program, after it becomes full, change `addLast(Y)` to `offerLast(Y)`. How must the result check change?
2. Change `getFirst()` to `removeFirst()` before the size check. Which downstream states change?
3. If a rejection must be reported to the sender, design an explicit business result instead of just logging and dropping the task.
4. Write an interleaving of two consumers where `isEmpty()` is false yet `removeFirst` still fails.
5. Why shouldn't a `null` error be handled by "waiting until the queue has space and retrying"?

This method group expresses a strong requirement: an element must be inserted, removed, or examined, otherwise failure is reported via an exception. Understanding the exact cause and the right overload lets an application handle errors without masking state or data violations.
