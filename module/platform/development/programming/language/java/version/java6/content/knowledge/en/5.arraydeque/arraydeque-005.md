# Fail-Fast Iterators and Modification-Detection Limits

## 1. Fail-fast is for detecting usage bugs

An `Iterator<E>` maintains state to traverse a structure: where the next element is, what remains to traverse, and what element was just returned. If the structure has elements added or removed while an iterator is active, the traversal state may no longer be valid.

`ArrayDeque`'s iterator has **fail-fast** behavior: when it detects an improper modification, it may throw `ConcurrentModificationException` to expose the bug early. Detection operates on a best-effort basis, not a guarantee to catch every modification. [ArrayDeque Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

Keep two ideas separate:

- If an exception occurs, look for the operation that modified the structure while the iterator was still in use.
- If no exception occurs, you cannot yet conclude that the traversal pattern is valid or that the program is safe when used across multiple threads.

**Fail-fast is a bug-detection tool; it is not a lock, transaction, or data-recovery mechanism.**

This lesson uses Java 17+. Short snippets are illustrative excerpts; the complete program in section 6 includes both valid examples and deliberate contract-violation experiments to observe detection limits.

## 2. "Concurrent" does not require two threads

A single thread can also modify a structure while iterating over it:

```java
Deque<String> jobs = new ArrayDeque<>(List.of("A", "B", "C"));
for (String job : jobs) {
    if (job.equals("A")) {
        jobs.removeFirst();
    }
}
```

The snippet above intentionally demonstrates improper usage. The `for-each` loop uses an iterator, while `jobs.removeFirst()` goes directly through the Deque to remove. The iterator is not updated via its own valid removal operation.

The exception named `ConcurrentModificationException` does not prove another thread intervened. The exception documentation clearly states that a sequence of calls violating the contract within a single thread can also cause this exception. [ConcurrentModificationException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ConcurrentModificationException.html).

What to look for is **two conflicting access paths**, not just thread-creation keywords:

```text
iterator currently traversing ArrayDeque
              +
an add/remove call via the Deque itself or another reference
              ↓
traversal state may become invalid
              ↓
may be detected via ConcurrentModificationException
```

Another variable pointing to the same Deque can still mutate that structure. Renaming a variable does not create a copy.

## 3. Supported removal approach: Iterator.remove()

With the iterator provided by ArrayDeque, you can remove the element just returned by `next()` using `iterator.remove()` itself:

```java
Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    int number = iterator.next();
    if (number % 2 == 0) {
        iterator.remove();
    }
}
```

The snippet assumes `numbers` is an already created `Deque<Integer>` and nothing else mutates it concurrently. This is a well-contracted mutation during iteration: the iterator removes the element just read and adjusts its own state.

Call rules:

1. There must be a successful `next()` call before calling `remove`.
2. For each element just returned by `next`, call `remove` at most once.
3. Do not replace the iterator's `remove` with `numbers.remove(number)`; that is a call through the structure, even if the desired result looks similar.

Calling `remove` before `next` or calling it twice after the same `next` throws `IllegalStateException`. That is a call-ordering error, distinct from `ConcurrentModificationException`. For `Iterator` in general, `remove` is an optional operation; `ArrayDeque` supports it. [Iterator.remove Contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html#remove()), [ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html).

Note: using `iterator.remove()` adjusts **only that iterator**. A second iterator created earlier is not made safe against changes simply because the first iterator removed properly.

## 4. Detection limits: hasNext is not a validation step

An easy-to-make faulty inference:

```text
hasNext() returns true
→ definitely no modifications occurred
→ next() will be safe
```

This inference has no basis once the structure has been modified in violation of contract. `hasNext()` must not be used as a lock or as a validity check for the entire dataset.

OpenJDK 25 source code shows that ArrayDeque's iterator tracks position and remaining element count, along with checks during certain traversal operations. For example, `hasNext` relies on the remaining count tracked by the iterator; other checks reside in `next` or `forEachRemaining`. Do not apply a "every operation compares a `modCount` variable" model to all iterators. [ArrayDeque Iterator Source](https://github.com/openjdk/jdk/blob/jdk-25-ga/src/java.base/share/classes/java/util/ArrayDeque.java).

Key takeaways:

- A modification may be detected on a call later than when the modification occurred.
- There are cases where a modification is not yet detected at the observed call.
- Detection behavior can vary across versions, Deque construction, traversal direction, or traversal method.
- Do not write business tests requiring "any external modification must throw an exception at this exact line."

A run without exceptions is merely an observation of that run. The best-effort contract itself limits what can be concluded.

## 5. Structural modification vs. element state modification

Compare:

| Operation | What changes |
|---|---|
| addLast, addFirst, pollFirst, remove, clear | Membership or data layout inside the Deque |
| iterator.remove after valid next | Removes an element via the path supported by the iterator |
| Setting job.done = true on an object inside the Deque | State of the object; does not itself add/remove Deque elements |

For example, a Deque holds references to `Job` objects. Changing `job.done` on the same thread does not itself alter the Deque's element count or reference order. Fail-fast is not a system monitoring every internal field of objects.

This has two consequences:

- Do not rely on fail-fast to detect business-data changes inside elements.
- Mutating a field without modifying structure may still require a separate synchronization contract if multiple threads read/write that object.

The program below uses elements with mutable fields to clarify this boundary and illustrate shallow copying.

## 6. Complete program: proper usage and detection experiments

Save as `FailFastLab.java`:

```java
import java.util.ArrayDeque;
import java.util.ConcurrentModificationException;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;

public final class FailFastLab {
    private FailFastLab() {
    }

    private static final class Job {
        private boolean done;
    }

    private static void removeDuringIteration() {
        Deque<Integer> numbers = new ArrayDeque<>(List.of(1, 2, 3, 4, 5));
        Iterator<Integer> iterator = numbers.iterator();
        while (iterator.hasNext()) {
            int value = iterator.next();
            if (value % 2 == 0) {
                iterator.remove();
            }
        }
        System.out.println("filtered=" + numbers);

        Iterator<Integer> check = numbers.iterator();
        try {
            check.remove();
        } catch (IllegalStateException ex) {
            System.out.println("remove before next=" + ex.getClass().getSimpleName());
        }
        check.next();
        check.remove();
        try {
            check.remove();
        } catch (IllegalStateException ex) {
            System.out.println("double remove=" + ex.getClass().getSimpleName());
        }
    }

    private static void observeExternalRemoval() {
        Deque<String> deque = new ArrayDeque<>(List.of("A", "B", "C"));
        Iterator<String> iterator = deque.iterator();
        deque.removeFirst();
        try {
            System.out.println("after removal hasNext=" + iterator.hasNext());
            System.out.println("after removal next=" + iterator.next());
        } catch (ConcurrentModificationException ex) {
            System.out.println("after removal detected=" + ex.getClass().getSimpleName());
        }
    }

    private static void observeExternalAppend() {
        Deque<String> deque = new ArrayDeque<>(16);
        deque.addAll(List.of("A", "B", "C"));
        Iterator<String> iterator = deque.iterator();
        deque.addLast("D");
        try {
            System.out.println("after append next=" + iterator.next());
        } catch (ConcurrentModificationException ex) {
            System.out.println("after append detected=" + ex.getClass().getSimpleName());
        }
    }

    private static void showShallowCopy() {
        Job job = new Job();
        Deque<Job> original = new ArrayDeque<>();
        original.addLast(job);
        Deque<Job> copy = new ArrayDeque<>(original);

        Iterator<Job> iterator = original.iterator();
        job.done = true;
        System.out.println("element state=" + iterator.next().done);
        original.clear();
        System.out.println("copy size=" + copy.size());
        System.out.println("same job=" + (copy.getFirst() == job));
        job.done = false;
        System.out.println("copy sees changed state=" + copy.getFirst().done);
    }

    public static void main(String[] args) {
        removeDuringIteration();
        observeExternalRemoval();
        observeExternalAppend();
        showShallowCopy();
    }
}
```

Compile and run:

```shell
javac -Xlint:all -Werror FailFastLab.java
java FailFastLab
```

**Stdout observed on Amazon Corretto 17.0.15 and Microsoft OpenJDK 21.0.9:**

```text
filtered=[1, 3, 5]
remove before next=IllegalStateException
double remove=IllegalStateException
after removal hasNext=true
after removal detected=ConcurrentModificationException
after append next=A
element state=true
copy size=1
same job=true
copy sees changed state=false
```

The lines from `observeExternalRemoval` and `observeExternalAppend` are contract-violation experiments, **not mandatory output for every JDK**. Both methods include a print branch when an exception is detected; other platforms may observe a different branch. The valid parts of the program do not depend on the outcome of these two experiments.

### 6.1. Iterator removing properly

`removeDuringIteration` removes 2 and 4 via `iterator.remove()`, leaving `[1, 3, 5]`. Two invalid `remove` calls produce `IllegalStateException`. They show that call-order rules are checked separately from external modification issues.

### 6.2. hasNext still true, next detects it

`observeExternalRemoval` creates an iterator, then removes the first element directly through the Deque before using the iterator. On the tested environments, `hasNext` stays `true`, while `next` throws an exception. That alone suffices to refute using `hasNext` as a modification check.

### 6.3. Modified, yet one next call does not detect it

`observeExternalAppend` prepares capacity, creates an iterator, and then appends D at the tail. In the observed output, `next` still returns A. This is an example of detection limits, not a pattern for continuing iteration after external modification.

Do not turn this observation into a rule that "appending at the tail is always safe." Changing creation details, data volume, or traversal methods can alter where detection happens.

### 6.4. Structural copy still shares element objects

`showShallowCopy` creates a new ArrayDeque from `original`. After `original` is cleared, `copy` still has one element. However, that element is still the same `job` object; changing `job.done` causes `copy` to see the new value.

Thus, copying a Deque can separate the structural container, yet does not automatically create a deep snapshot of each element's state.

## 7. Choosing a handling pattern by purpose

### Conditional removal during iteration

Use a `while (iterator.hasNext())` loop, read with `next`, and remove with `iterator.remove` itself as in the complete program.

If you only need to filter by a predicate, you can use a collection-level operation:

```java
numbers.removeIf(number -> number % 2 == 0);
```

This illustrates a standalone filter on `numbers` as an `ArrayDeque<Integer>`. The predicate should only inspect the element, not add/remove on the same Deque. Do not continue using an old iterator created before this filter operation.

### Draining all elements to process them

If the goal is to consume work, no iterator is needed:

```java
String job;
while ((job = jobs.pollFirst()) != null) {
    System.out.println("process " + job);
}
```

This snippet assumes `jobs` is an `ArrayDeque<String>` with no other unsynchronized mutator. `ArrayDeque` prohibits `null` elements, so `null` from `pollFirst` serves as an empty signal. The loop mutates the Deque in accordance with consumption, without leaving a separate iterator behind.

### Multi-step additions/removals based on traversal results

You can split into two phases: iterate to compute a list of changes, finish using the iterator, and then apply the changes. Define whether target elements are identified by identity or by value, especially when duplicates exist.

If you must keep iterating old data while modifying the original structure, you can create a structural copy and iterate over the copy. Creating the copy must also occur under safe access conditions; copying while the source is being unsynchronizedly modified does not magically produce a consistent snapshot.

### Do not put mutating operations inside forEachRemaining

Do not infer that because `iterator.remove` is valid inside a `next`/`remove` loop, it is also valid inside the consumer passed to `forEachRemaining`. The Iterator contract does not guarantee behavior if the handler modifies the structure, even via `remove`, unless the implementing class publishes a specific policy. If element-by-element removal is needed, an explicit loop preserves proper sequencing. [Iterator.forEachRemaining](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html#forEachRemaining(java.util.function.Consumer)).

## 8. Fail-fast does not substitute for synchronization

`ArrayDeque` is not safe for concurrent access without proper synchronization. If protecting with a lock, every relevant reader/writer must follow the same protocol; locking only when creating the iterator and then iterating outside the lock does not protect the entire traversal.

Depending on requirements, you may need one of these designs:

- One thread owns the ArrayDeque and other threads send requests to it.
- A shared lock protects both the traversal and related mutations.
- A copy is created consistently for processing outside the lock, with a clear policy for element objects.
- A concurrent data structure with an appropriate iteration contract.

For example, `ConcurrentLinkedDeque` has safe concurrent operations and weakly consistent iterators. That differs from the fail-fast contract and does not mean an atomic snapshot of all data. Switching structures requires re-evaluating requirements regarding which modifications a traverser may see. [ConcurrentLinkedDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedDeque.html).

Do not catch `ConcurrentModificationException` and retry indefinitely as a way to "wait for data to settle." Some side effects of the prior traversal pass may already have occurred, such as logging, summing, or invoking handlers. The exception does not roll back those effects; blindly retrying without proper design can cause duplicate processing.

## 9. Meaningful testing approaches

Test the guarantees of correct code:

1. After filtering with `iterator.remove`, the retained elements and their order are correct.
2. Elements to process are neither skipped nor processed twice under the chosen contract.
3. Consuming with `poll` ends in the expected state.
4. When using a copy, the original and copy mutate independently to the required degree; element immutability is evaluated separately.
5. With multiple threads, test ownership/synchronization mechanisms and business invariants.

You can write experiments to observe fail-fast behavior on a specific version, but do not use them to prove that every invalid modification is caught. Observing no exception is not a criterion confirming concurrency safety.

Self-practice:

- Replace the removal in the iterator loop with `numbers.remove(value)`. Identify why this is a different access path, even though both intend to remove an even number.
- Create two iterators before removing through one of them. Explain why the remaining iterator does not receive the same state-adjustment guarantee.
- Change how the Deque is constructed in the append experiment, then record the outcome on your JDK. Distinguish implementation observations from the API contract.
- Replace `Job` with an immutable type and identify which shared-state issue is eliminated.
- Design a way to traverse and update a work queue without relying on catching `ConcurrentModificationException`.

The core principle when using ArrayDeque's iterator is maintaining **a single well-contracted mutation path throughout traversal**. Fail-fast helps detect a portion of violations; correctness still comes from the access rules established by the program.
