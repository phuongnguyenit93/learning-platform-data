# Null Element Rules and Return Value Semantics

## 1. Why Does Deque Use null as a Signal?

When taking an element from the front of a queue, a program needs to know two things: whether there is an element to take, and if so, what that element is.

With `Deque<E>`, `pollFirst()` retrieves and removes the first element; if empty, the method returns `null`. `peekFirst()` inspects the first element without removing it; if empty, it also returns `null`.

This design is unambiguous when elements in the structure are always non-`null`:

```text
has data: pollFirst() → an object of type E
empty:    pollFirst() → null
```

If storing `null` is allowed, two cases can both return `null`: "no element available" and "the retrieved element itself is `null`". Therefore, knowing the **element rules of the implementation class** is necessary to interpret return values accurately. The `Deque` contract discourages inserting `null` even when an implementation allows it. [Deque Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).

This article uses APIs still applicable on Java 17+, focusing on reading return values accurately and choosing how to handle empty state. JDK 6 is not required.

## 2. Deque Is an Interface; Null Acceptance Depends on the Implementation

| Implementation | Stores `null` elements? | Consequence when using `poll`/`peek` |
|---|---|---|
| `ArrayDeque` | No | `null` signals no element at the queried end |
| `LinkedList` when used as `Deque` | Yes | `null` can be data or an empty signal |
| `LinkedBlockingDeque` | No | `null` signals no element for non-blocking `poll`/`peek` |

`ArrayDeque` rejects `null` elements; inserting `null` via `addFirst`, `addLast`, `offerFirst`, `offerLast`, or `push` throws `NullPointerException`. `offer` does not convert invalid input into `false`. [ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

`LinkedList` permits `null` under its current contract. Declaring a variable as `Deque<String>` does not forbid `null` when the underlying object is a `LinkedList`. [LinkedList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedList.html).

`LinkedBlockingDeque` also rejects `null`; the capacity parameter in the example below is a real upper bound on the number of elements. [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

Short code snippets in the explanations are illustrative excerpts. The standalone program with imports, `main` method, run commands, and stdout is in Section 6.

## 3. Reading Results by Operation Group

### 3.1. Removing and Examining: E or null

| Method | When an element exists | When empty | Removes the element? |
|---|---|---|---|
| `pollFirst()` | Returns front element | `null` | Yes |
| `pollLast()` | Returns back element | `null` | Yes |
| `peekFirst()` | Returns front element | `null` | No |
| `peekLast()` | Returns back element | `null` | No |

`poll()` is equivalent to `pollFirst()`; `peek()` is equivalent to `peekFirst()`. The returned value is **the element**, not a success flag.

With a `Deque` that does not store `null`, a non-`null` return from `pollFirst` indicates the operation removed an element. With `peekFirst`, a non-`null` value only indicates an element was observed at the time of the call; it does not mean the element was consumed.

### 3.2. Removing and Examining via Exception-Throwing Variants

| Method | When an element exists | When empty |
|---|---|---|
| `removeFirst()`, `removeLast()` | Returns and removes element | `NoSuchElementException` |
| `getFirst()`, `getLast()` | Returns element without removing | `NoSuchElementException` |
| `pop()` | Returns and removes front element | `NoSuchElementException` |

No-argument `remove()` is equivalent to `removeFirst()`; `element()` is equivalent to `getFirst()`.

**"Throws when empty" does not mean "the return value is always non-null".** If a `LinkedList` actually holds `null` at the front, `removeFirst()` removes that element successfully and returns `null`. The exception occurs only when there is no element to remove. This case is verified in the full program.

Naming relationships and empty-state handling are specified in the [Deque contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Deque.html).

### 3.3. Inserting: true, false, void, and Exceptions

For capacity-bounded structures:

- `offerFirst(e)`/`offerLast(e)`: returns `true` if insertion succeeds, `false` if no room remains.
- `addFirst(e)`/`addLast(e)`/`push(e)`: returns `void`; throws `IllegalStateException` if full.
- `add(e)`: returns `boolean`, yet throws an exception instead of returning `false` when unable to insert due to being full.

"No room left" is a capacity state. "Passing `null` to a structure that forbids `null`" is an input violation. Do not fold these two situations into the same handling branch.

`false` from `offerLast` also does not mean the structure is empty. In the capacity-1 example, after holding A, inserting B fails and returns `false`; A remains in the structure. [LinkedBlockingDeque.offerLast](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html#offerLast(E)), [LinkedBlockingDeque.addLast](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html#addLast(E)).

## 4. When null Causes Information Loss

Consider a `Deque` implemented by `LinkedList`:

```text
initial state: [null, "tail"]
peekFirst() → null; state is still [null, "tail"]
pollFirst() → null; state has ["tail"] left
```

If you look only at `null` and conclude "the queue has no work", the program misinterprets the state.

An error-prone loop:

```java
Deque<String> messages = new LinkedList<>();
messages.addLast(null);
messages.addLast("tail");

String message;
while ((message = messages.pollFirst()) != null) {
    System.out.println(message);
}
```

The loop stops right at the first `null` element. It removed the `null` element, yet never processed `"tail"`. The issue is not the loop syntax; the stopping condition does not match the domain of stored values.

Three design directions have distinct meanings:

1. **Forbid `null` at the point data enters.** Choose `ArrayDeque` or validate inputs so `null` unambiguously means "no element".
2. **Represent domain states with explicit objects.** For example, a task of type "stop", "skip", or "empty content"; these remain non-`null` objects.
3. **If you must process a structure containing `null` on one thread,** you can check emptiness and then remove with `removeFirst`, handling `null` as a valid element. This two-step flow assumes nothing else mutates the structure in between.

Wrapping `Optional.ofNullable(messages.pollFirst())` after removal does not recover the lost information: both a `null` element and an empty state become `Optional.empty()`. Fix the data model or the retrieval protocol instead.

## 5. Null Element, Null Reference, and Null Field Are Three Different Things

### The Deque Reference Is null

```java
Deque<String> messages = null;
messages.pollFirst();
```

The call throws `NullPointerException` because there is no `Deque` object to execute the operation. It never reaches any "if empty return null" logic. An empty `Deque` is still a valid object, created with `new ArrayDeque<>()`.

### The Inserted Element Is null

```java
Deque<String> messages = new ArrayDeque<>();
messages.offerLast(null);
```

Here a `Deque` object exists; the error is that the element violates `ArrayDeque`'s prohibition of `null`.

### An Element Object Has a null Field

```java
record Message(String id, String note) {
}

Deque<Message> messages = new ArrayDeque<>();
messages.addLast(new Message("m1", null));
```

The reference to `Message` is non-`null`, so `ArrayDeque` accepts it. It does not inspect every field inside the element. If `note` must be present, the application must validate it according to `Message`'s contract.

Similarly, elements `""`, `0`, or `false` do not mean `null`. An empty string or zero can still be valid data; how they are handled is decided by the business domain.

## 6. Complete Runnable Java 17+ Program

Save as `DequeResultLab.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedList;
import java.util.NoSuchElementException;
import java.util.concurrent.LinkedBlockingDeque;

public final class DequeResultLab {
    private DequeResultLab() {
    }

    public static void main(String[] args) {
        Deque<String> safe = new ArrayDeque<>();
        System.out.println("empty peek=" + safe.peekFirst());
        System.out.println("empty poll=" + safe.pollFirst());
        System.out.println("offer=" + safe.offerLast("ready"));
        System.out.println("peek=" + safe.peekFirst());
        System.out.println("size after peek=" + safe.size());
        System.out.println("poll=" + safe.pollFirst());
        System.out.println("size after poll=" + safe.size());

        try {
            safe.removeFirst();
        } catch (NoSuchElementException ex) {
            System.out.println("empty remove=" + ex.getClass().getSimpleName());
        }
        try {
            safe.getLast();
        } catch (NoSuchElementException ex) {
            System.out.println("empty get=" + ex.getClass().getSimpleName());
        }
        try {
            safe.offerLast(null);
        } catch (NullPointerException ex) {
            System.out.println("null offer=" + ex.getClass().getSimpleName());
        }
        System.out.println("size after null failure=" + safe.size());

        Deque<String> permissive = new LinkedList<>();
        permissive.addLast(null);
        permissive.addLast("tail");
        System.out.println("nullable peek=" + permissive.peekFirst());
        System.out.println("nullable size=" + permissive.size());
        System.out.println("nullable poll=" + permissive.pollFirst());
        System.out.println("remaining=" + permissive);
        permissive.addFirst(null);
        System.out.println("remove stored null=" + permissive.removeFirst());
        System.out.println("still remaining=" + permissive);

        Deque<String> bounded = new LinkedBlockingDeque<>(1);
        System.out.println("bounded offer A=" + bounded.offerLast("A"));
        System.out.println("bounded offer B=" + bounded.offerLast("B"));
        try {
            bounded.addLast("B");
        } catch (IllegalStateException ex) {
            System.out.println("full add=" + ex.getClass().getSimpleName());
        }
        System.out.println("bounded contents=" + bounded);
        System.out.println("bounded poll=" + bounded.pollFirst());
        System.out.println("remove missing=" + bounded.remove("missing"));
    }
}
```

Compile and run:

```shell
javac -Xlint:all -Werror DequeResultLab.java
java DequeResultLab
```

Stdout:

```text
empty peek=null
empty poll=null
offer=true
peek=ready
size after peek=1
poll=ready
size after poll=0
empty remove=NoSuchElementException
empty get=NoSuchElementException
null offer=NullPointerException
size after null failure=0
nullable peek=null
nullable size=2
nullable poll=null
remaining=[tail]
remove stored null=null
still remaining=[tail]
bounded offer A=true
bounded offer B=false
full add=IllegalStateException
bounded contents=[A]
bounded poll=A
remove missing=false
```

### Why Do These Results Mean Different Things?

**Empty ArrayDeque:** `peek`/`poll` return `null`; `remove`/`get` throw exceptions. With data `"ready"`, `peek` leaves size unchanged, while `poll` reduces size from 1 to 0.

**Inserting null into ArrayDeque:** `offerLast(null)` throws an exception. Size after the failed call remains 0; no `null` element was inserted.

**LinkedList containing null:** `nullable peek=null` appears alongside size 2. After `poll`, `"tail"` remains. After re-inserting `null` at the front, `removeFirst` returns `null` successfully and still leaves `tail`. This line distinguishes "the returned element is `null`" from "no element exists".

**Bounded Deque:** inserting A succeeds, inserting B with `offer` returns `false`, and inserting B with `addLast` throws an exception. Failed insertions do not evict A.

**remove with an argument:** `remove("missing")` returns `false` because no matching element was found to delete. This is not no-argument `remove()`. Read the full method signature before interpreting a boolean result. [LinkedBlockingDeque.remove(Object)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html#remove(java.lang.Object)).

The `catch` blocks in the example help observe the API contracts. In application code, frequent empty or full states can be handled with `poll`/`offer` and explicit conditional branches, rather than intentionally triggering exceptions for control flow.

## 7. Writing Code That Handles Results Per Contract

### Taking an Element That Might Not Exist

Assuming the structure is guaranteed not to hold `null`:

```java
String next = messages.pollFirst();
if (next == null) {
    System.out.println("no message available");
} else {
    System.out.println("process " + next);
}
```

The branch relies on **the result of the removal operation itself**. It does not need to check size beforehand before taking.

### Watch Out for Auto-Unboxing

```java
Deque<Integer> counts = new ArrayDeque<>();
int next = counts.pollFirst();
```

The code compiles yet throws `NullPointerException` at runtime: `poll` returns `null` because the deque is empty, and Java attempts to convert that `Integer` reference to `int`. This exception arises from unboxing, not because `poll` throws when empty. [JLS §5.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8).

Explicit branching approach:

```java
Integer next = counts.pollFirst();
if (next != null) {
    int value = next;
    System.out.println(value);
}
```

If the domain has a default value when empty, apply that default only after distinguishing the empty state from real data. Do not assume zero means "no data".

### When an Element Must Always Exist

If the program has established an invariant requiring the `Deque` to be non-empty, `removeFirst` can be appropriate: the exception exposes invariant violations. That condition must be justified by program logic, not merely an earlier check that could become stale.

Do not catch every `NullPointerException` and treat it as "empty". The same exception type can come from a `null` `Deque` reference, inserting a `null` element, unboxing, or a bug while processing the element. Catching too broadly hides the real cause.

## 8. Limits of Signals in Concurrent Processing

A `null` from a non-blocking `poll` only reflects that no element could be taken in that call. It does not by itself tell you:

- Whether the producer has finished.
- Whether new work will arrive in the future.
- Whether another thread just took the task.
- Whether the entire system has finished processing.

`ArrayDeque` and `LinkedList` do not automatically provide synchronization to share a mutating structure across multiple threads. Checking `isEmpty()` and then removing is two operations; an appropriate concurrency contract is needed if the check result is meant to guard the subsequent removal.

If you need to wait for an element, `LinkedBlockingDeque` has `takeFirst()`; if you need to wait for space, it has `putLast(e)`. Timed variants can report inability to remove/insert when the timeout expires. Those are different contracts from the non-blocking `poll`/`offer` in the sample program. [LinkedBlockingDeque.takeFirst](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html#takeFirst()), [LinkedBlockingDeque.putLast](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html#putLast(E)).

A workflow termination signal must be designed explicitly. With structures that forbid `null`, you cannot insert `null` as a "poison pill"; use an explicit non-`null` message of a clear type, with shutdown rules agreed upon by all participants.

## 9. Self-Verification Exercises

1. With a `LinkedList` currently containing `[null, "A"]`, predict the value and size after each of `peekFirst`, `pollFirst`, `removeFirst`. Keep examining and removing separate.
2. Modify the nullable example into a loop that stops when `poll` returns `null`. Identify which elements remain and write down the input precondition needed for that loop to be correct.
3. Run the auto-unboxing snippet with an empty `Deque<Integer>`; then insert element `0`. Explain why `0` is data whereas `null` is no element in `ArrayDeque`.
4. With capacity 1 currently holding A, call `offerLast("B")`, `peekFirst()`, and `pollFirst()`. Predict in turn the boolean, the examined element, and the removed element.
5. Design a contract for a function accepting a `Deque` to consume all data: specify whether `null` is allowed, whether the input is mutated, and whether anything mutates the structure concurrently.

A return value is meaningful only alongside **the method signature, the structure's state, and the element policy**. Specifying all three keeps `null`/`false` handling purposeful and keeps programming bugs distinct from normal empty or full states.
