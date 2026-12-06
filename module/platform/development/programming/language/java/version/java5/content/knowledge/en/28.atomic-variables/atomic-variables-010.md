# AtomicStampedReference and AtomicMarkableReference

## 1. Why does CAS sometimes need an extra stamp or mark?

`AtomicReference<V>` allows replacing a reference using CAS: the update succeeds only when the current reference is still the exact observed object. This solves many race conditions, but has a limitation: CAS only looks at the current state of the reference.

A situation can occur:

1. Thread A reads reference A.
2. Thread B changes A to B.
3. Thread B changes B back to A.
4. Thread A runs CAS expecting A and may succeed.

The current reference returned to the exact object A, yet the state changed in between. This is the **ABA** problem. If algorithm correctness depends on the state never having changed, comparing only the reference is insufficient.

Java provides two atomic reference types with metadata:

- `AtomicStampedReference<V>` pairs a reference with an `int` stamp. CAS checks both reference identity and the stamp.
- `AtomicMarkableReference<V>` pairs a reference with a `boolean` mark. CAS checks both reference identity and the mark state.

Both belong to `java.util.concurrent.atomic`, exist since Java 5, and are still used in modern Java. They are useful for state machines and concurrent algorithms that need to attach a version or status flag to a reference.

## 2. State pairs updated atomically

Both classes manage a logical pair:

```text
AtomicStampedReference<V>
    (reference, stamp:int)

AtomicMarkableReference<V>
    (reference, mark:boolean)
```

The core point is that CAS operates on **the whole pair**:

- With stamped reference, expected reference and expected stamp must match together.
- With markable reference, expected reference and expected mark must match together.
- If one component does not match, the operation fails and does not update the state pair.
- References are compared by identity, not by `equals()`.

Metadata accompanying the reference allows the algorithm to detect certain intermediate changes that a plain `AtomicReference` cannot detect.

Do not think of a stamp or mark as a mechanism that automatically locks objects. They only extend the CAS condition of a reference cell; the application must still design state transition rules, object lifecycles, and contention handling.

## 3. AtomicStampedReference: a reference with a version stamp

`AtomicStampedReference<V>` stores a reference and an integer stamp. The stamp is commonly used as a version or generation of the reference.

Initialization:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "state-A";

AtomicStampedReference<String> state =
        new AtomicStampedReference<String>(initial, 0);
```

The two initial components are:

- Reference: object `initial`.
- Stamp: `0`.

When state changes, the application typically increments the stamp according to a consistent convention:

```java
state.set("state-B", 1);
```

`set(reference, stamp)` replaces the state pair atomically. It does not check the expected state; if multiple threads need conditional updates, use `compareAndSet`.

The stamp does not auto-increment. Application code itself decides the next stamp value and must ensure all update paths follow the same rule.

## 4. Reading reference and stamp consistently with get(holder)

The API provides the method:

```java
V get(int[] stampHolder)
```

The method returns the current reference and writes the corresponding stamp into the first element of the passed array.

```java
int[] stampHolder = new int[1];

String reference = state.get(stampHolder);
int stamp = stampHolder[0];
```

This is how to read the reference/stamp pair in a single consistent operation. Avoid reading separately:

```java
String reference = state.getReference();
int stamp = state.getStamp();
```

If another thread changes the pair between the two calls, the reference may belong to one version while the stamp belongs to another. When a pair is needed as `expected` for CAS, use `get(stampHolder)`.

`getReference()` and `getStamp()` remain useful when only a single component is needed; they should not be combined into a logical snapshot via two independent reads under concurrent updates.

## 5. compareAndSet checks both reference and stamp

General signature:

```java
boolean compareAndSet(
        V expectedReference,
        V newReference,
        int expectedStamp,
        int newStamp)
```

CAS succeeds only when:

1. The current reference is identical to `expectedReference` by identity.
2. The current stamp equals `expectedStamp`.
3. Replacing the pair with `(newReference, newStamp)` is performed atomically.

Example:

```java
Object first = new Object();
Object second = new Object();

AtomicStampedReference<Object> ref =
        new AtomicStampedReference<Object>(first, 10);

boolean changed = ref.compareAndSet(
        first,
        second,
        10,
        11);
```

If another thread changed the stamp to 12, even if the reference is still `first`, the CAS above fails. If the reference changed to another object while the stamp is still 10, CAS also fails.

This enables distinguishing two states that share the same reference but have different generations.

## 6. ABA example: reference returns, but stamp changed

The following snippet illustrates a deterministic state transition sequence:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

public class StampedAbaDemo {
    public static void main(String[] args) {
        Object a = new Object();
        Object b = new Object();

        AtomicStampedReference<Object> ref =
                new AtomicStampedReference<Object>(a, 0);

        int[] holder = new int[1];
        Object observedReference = ref.get(holder);
        int observedStamp = holder[0];

        // Mô phỏng thread khác thực hiện A -> B -> A.
        boolean firstChange = ref.compareAndSet(a, b, 0, 1);
        boolean secondChange = ref.compareAndSet(b, a, 1, 2);

        // Thread cũ dùng cặp đã đọc trước khi có hai thay đổi.
        boolean staleUpdate = ref.compareAndSet(
                observedReference,
                new Object(),
                observedStamp,
                3);

        System.out.println(firstChange);  // true
        System.out.println(secondChange); // true
        System.out.println(staleUpdate);  // false
    }
}
```

The old thread read the pair `(a, 0)`. After the update sequence, the current state is `(a, 2)`. The reference returned to the same object `a`, yet the stamp differs so the stale CAS fails.

If only `AtomicReference` were used, CAS expecting `a` could succeed after the reference returned to A. The stamp helps detect the state transition sequence in this example.

## 7. Stamps must be managed as a protocol version

`AtomicStampedReference` does not automatically increment the stamp when the reference changes. The application must specify:

- When the stamp increments.
- Whether keeping the stamp unchanged when the reference changes is allowed.
- Which states count as a new generation.
- Which threads have the right to produce the next version.
- How overflow and wrap-around are handled.

A common convention is that every meaningful state transition increments the stamp:

```java
for (;;) {
    int[] holder = new int[1];
    Config current = configRef.get(holder);
    int oldStamp = holder[0];

    Config updated = current.withNewOption();

    if (configRef.compareAndSet(
            current, updated, oldStamp, oldStamp + 1)) {
        break;
    }
}
```

If CAS fails, re-read both reference and stamp and recompute. Do not reuse the old stamp with a new reference.

The snippet assumes `Config` can produce a new version via `withNewOption()` and that this operation has no non-repeatable side effects.

## 8. Limits of int stamps

The stamp is a 32-bit signed `int`. If the application increments the stamp continuously, it can wrap from the maximum value to the minimum value and eventually return to an old value.

Therefore, the stamp is not an infinite version. This mechanism reduces ABA risk when the protocol ensures the stamp cannot return to the same value during the lifetime of a CAS operation holding the expected state.

If wrap-around can occur while a thread holds a stale snapshot, an old reference/stamp pair could reappear and ABA could still happen.

Several design options:

- Evaluate the rate of change and the maximum duration an operation can hold an expected state.
- Use a generation with a sufficiently wide range and consistent increment rules.
- If a wider version is needed, store an immutable version object containing a `long generation` inside `AtomicReference`; still account for overflow theoretically.
- Minimize the duration of holding old snapshots and avoid letting CAS operations stall for long periods.

Do not use the stamp as a calendar timestamp. It is state version metadata, not wall-clock time.

## 9. attemptStamp: changing the stamp when the reference still matches

`attemptStamp(expectedReference, newStamp)` tries to replace the stamp if the current reference is still the expected reference:

```java
boolean stamped = ref.attemptStamp(currentReference, nextStamp);
```

This method does not replace the reference. It is useful when the protocol needs to mark a new generation for the same object reference.

However, `attemptStamp` checks only the reference and does not accept an expected stamp. If multiple threads can update the stamp concurrently, note that the operation does not verify the old stamp the caller observed. When both components of the state pair must be verified before transitioning, use `compareAndSet(expectedReference, newReference, expectedStamp, newStamp)`.

Example:

```java
int[] holder = new int[1];
Config current = ref.get(holder);
int currentStamp = holder[0];

boolean changed = ref.compareAndSet(
        current, current, currentStamp, currentStamp + 1);
```

Here CAS checks both the reference and the stamp, keeping the reference unchanged while incrementing the version.

## 10. AtomicMarkableReference: a reference with a mark bit

`AtomicMarkableReference<V>` stores a reference along with a boolean flag. A mark typically represents a binary state such as:

- Unmarked / marked.
- Still valid / marked for removal.
- Not logically deleted / logically deleted.

Initialization:

```java
import java.util.concurrent.atomic.AtomicMarkableReference;

Node node = new Node();

AtomicMarkableReference<Node> next =
        new AtomicMarkableReference<Node>(node, false);
```

In the example, the state pair is `(node, false)`. When marking is needed:

```java
next.set(node, true);
```

`set` replaces both reference and mark atomically. If conditional updating is needed, use `compareAndSet` or `attemptMark`.

Unlike a stamp, a mark has only two values. It represents a status flag, not a generation counter.

## 11. Reading reference and mark consistently with get(holder)

The API has the method:

```java
V get(boolean[] markHolder)
```

How to read the pair:

```java
boolean[] markHolder = new boolean[1];

Node reference = next.get(markHolder);
boolean marked = markHolder[0];
```

The method returns the reference and writes the corresponding mark into the first element of the array.

If `getReference()` and then `isMarked()` are read separately, another thread can change the pair between the two calls. When a consistent snapshot of the reference/mark pair is needed to make a CAS decision, use `get(markHolder)`.

`getReference()` and `isMarked()` suit cases where only one component needs to be observed; do not combine them into an atomic state pair using two separate reads.

## 12. compareAndSet checks reference and mark

General signature:

```java
boolean compareAndSet(
        V expectedReference,
        V newReference,
        boolean expectedMark,
        boolean newMark)
```

The operation succeeds when the current reference matches `expectedReference` by identity and the current mark equals `expectedMark`. The new pair is published atomically.

Example:

```java
Node node = new Node();

AtomicMarkableReference<Node> ref =
        new AtomicMarkableReference<Node>(node, false);

boolean marked = ref.compareAndSet(
        node,
        node,
        false,
        true);
```

The reference remains the same `node` object, while the mark transitions from `false` to `true`. CAS succeeds only if the prior state was literally `(node, false)`.

If another thread already marked it first, CAS with expected mark `false` fails. If the reference changed to another node, CAS also fails.

## 13. attemptMark: updating the flag only if the reference still matches

`attemptMark(expectedReference, newMark)` attempts to update the mark if the current reference is still `expectedReference`:

```java
boolean changed = ref.attemptMark(node, true);
```

It does not replace the reference and does not accept an expected mark. Therefore, this method fits when the goal is simply attempting to attach a flag to the exact current reference.

If logic requires verifying that the old pair was still `(node, false)` before transitioning to `(node, true)`, use `compareAndSet(node, node, false, true)`.

This is an important distinction when multiple threads mark, unmark, or replace references concurrently.

## 14. Example of logical deletion in a linked structure

In some lock-free data structures, a node may be **logically marked for deletion** before being physically unlinked from the structure. The mark is attached to the `next` reference so other threads know the node is no longer valid.

Simple model example:

```java
import java.util.concurrent.atomic.AtomicMarkableReference;

final class Node {
    final String value;
    final AtomicMarkableReference<Node> next;

    Node(String value, Node successor) {
        this.value = value;
        this.next = new AtomicMarkableReference<Node>(
                successor, false);
    }
}

public final class MarkNodeDemo {
    public static void main(String[] args) {
        Node successor = new Node("B", null);
        Node current = new Node("A", successor);

        boolean[] markHolder = new boolean[1];
        Node observedNext = current.next.get(markHolder);
        boolean observedMark = markHolder[0];

        // Đánh dấu liên kết của node A là logically deleted.
        boolean deleted = current.next.compareAndSet(
                observedNext,
                observedNext,
                observedMark,
                true);

        System.out.println(deleted);
        System.out.println(current.next.isMarked());
    }
}
```

The example only illustrates attaching a mark to a link. A complete lock-free linked list algorithm must also handle predecessors bypassing marked nodes, multiple threads unlinking concurrently, retries on CAS failure, and node lifecycle management. Two lines of marking cannot be treated as a complete safe deletion algorithm.

## 15. A mark is not a version: limits regarding ABA

A markable reference has one bit, so it distinguishes only two states. If the mark transitions `false → true → false` while the reference remains A, a thread holding a stale `(A, false)` snapshot can succeed with CAS again when the current pair returns to `(A, false)`.

Similarly, if a protocol changes the reference A → B → A and simultaneously restores the mark to its initial value, the pair can repeat.

```text
Thread A: read (A, false) ---------------- CAS
Thread B:             (A,false)
                           |
                           v
                       (A,true)
                           |
                           v
                       (A,false)

Cặp quay lại trạng thái cũ:
CAS của A có thể thành công.
```

Therefore:

- MarkableReference is useful when a logical state flag is needed.
- StampedReference is more suitable when consecutive generations need to be distinguished.
- MarkableReference is not a full replacement for a version counter.
- Both help detect ABA only if metadata is updated under a protocol that prevents the old pair from returning within the protected operation window.

## 16. Reading the state pair and checking the mark before processing

A consumer can retrieve the reference/mark pair in one operation:

```java
boolean[] markHolder = new boolean[1];
Node node = ref.get(markHolder);

if (node != null && !markHolder[0]) {
    process(node);
}
```

However, after reading and before processing, another thread can still mark or replace the reference. The snapshot is consistent only at read time; it does not lock the object or prevent subsequent changes.

If processing is allowed only while the node remains unmarked, a claim protocol or state-transition CAS is needed to win the right to process. Simply checking the mark and calling `process` does not establish exclusive ownership.

For example, a state can transition from unclaimed to claimed by CASing the mark `false → true`. However, the meaning of the mark must be defined clearly: if the mark means deleted, it cannot simultaneously be used to mean claimed. With multiple states, use a dedicated state object/version rather than stuffing multiple meanings into one bit.

## 17. Memory visibility and state publication

Both atomic reference classes provide memory consistency effects under the atomic package contract. When a thread creates an object, initializes state, and publishes the reference through an atomic operation, a thread reading via the atomic reference can see the published state under the corresponding memory relationship.

Example:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicStampedReference<Config> configRef =
        new AtomicStampedReference<Config>(
                new Config("https://old", 1000), 0);

// Writer
Config next = new Config("https://new", 1500);
configRef.set(next, 1);

// Reader
int[] stampHolder = new int[1];
Config observed = configRef.get(stampHolder);
int version = stampHolder[0];
```

The reader receives a consistent reference/version pair. The `final` fields of `Config` are initialized in the constructor and the object is not modified after publication.

If the referenced object continues to be mutated after publication, the stamp/mark does not automatically synchronize those fields. Use immutable state or separate synchronization for mutable data.

## 18. Comparing AtomicReference, StampedReference, and MarkableReference

| Mechanism | Metadata | CAS checks | Typical purpose |
|---|---|---|---|
| `AtomicReference<V>` | None | Reference identity | Conditionally replacing a single reference |
| `AtomicStampedReference<V>` | `int stamp` | Reference identity + stamp | Tracking generation/version, mitigating ABA |
| `AtomicMarkableReference<V>` | `boolean mark` | Reference identity + mark | Status flag, logical deletion |

Choose according to business semantics:

- Only need to replace a reference if it has not changed: `AtomicReference`.
- Need to detect one or more generation transitions: `AtomicStampedReference`.
- Only need a single state-marking bit: `AtomicMarkableReference`.
- Need multiple state fields or complex transitions: consider an immutable state object with `AtomicReference` or a lock.

Do not use stamps in every case. Extra metadata makes the protocol more complex and requires all writers to follow the update rules accurately.

## 19. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reading reference and stamp with two separate getters | Can mix two different versions | Use `get(stampHolder)` |
| Reading reference and mark with two separate getters | Can observe an inconsistent pair | Use `get(markHolder)` |
| Thinking stamps auto-increment | Updates may keep the same version | Define and update stamps consistently yourself |
| Reusing old stamps | ABA can still occur | Increment generation on each transition that must be distinguished |
| Ignoring `int` wrap-around | Versions can return to old values | Analyze update rate and CAS window |
| Using a mark as a version counter | `false → true → false` can repeat state pairs | Use stamped reference when generations are needed |
| Thinking marking automatically removes a node from a linked list | Node remains in the physical structure | Perform logical deletion and physical unlinking per the algorithm |
| Simply reading mark and processing | Another thread can change state after the read | Use a CAS claim or synchronization protocol |
| Using `attemptStamp`/`attemptMark` when verifying old metadata is needed | Only the reference is checked | Use `compareAndSet` to verify the whole pair |
| Thinking an atomic reference makes the object thread-safe | Mutable fields still have data races | Immutable objects or separate synchronization |
| Multiple writers updating metadata with inconsistent rules | Stamp/mark loses meaning | Standardize all transition paths |

## 20. Practice exercises

**Context:** A concurrent data structure holds a reference to a configuration version or node. Threads can change state while another thread is preparing a CAS.

### Exercise A — Detecting ABA with a stamp

1. Create objects A and B.
2. Initialize `AtomicStampedReference` at `(A, 0)`.
3. Have an observer thread read both reference and stamp.
4. Simulate A → B → A with the stamp incrementing each time.
5. Use the old expected pair to CAS and verify it fails.

### Exercise B — Mark for logical deletion

1. Create a node with an `AtomicMarkableReference` to its successor.
2. Read the reference/mark pair using `get(boolean[])`.
3. CAS the mark `false → true` while keeping the reference unchanged.
4. Have two threads attempt to mark simultaneously; only one thread can transition from `false` to `true`.
5. Distinguish logical deletion from physical unlinking.

### Exercise C — Comparing attempt and compare

1. Try `attemptStamp` with an expected reference.
2. Have another thread change the stamp before the operation.
3. Observe that `attemptStamp` does not verify the old stamp.
4. Repeat using `compareAndSet` with the expected stamp.
5. Explain when verifying the entire state pair is necessary.

### Exercise D — One-bit mark limits

1. Read the pair `(A, false)`.
2. Change the mark `false → true → false`.
3. Try CAS with the initial expected pair.
4. Explain why the pair can repeat.
5. Replace markable reference with stamped reference and increment generation.

### Exercise E — Designing a protocol

Choose a use case such as session state, node deletion, or runtime configuration. Define:

- Which object the reference represents.
- What the stamp or mark means.
- Which transitions must update metadata.
- How CAS failure is handled.
- What prevents an old state pair from reappearing during the operation window.
- Who is responsible for cleaning up resources or unlinking nodes.

**Completion criteria:** correctly explain CAS on reference/metadata pairs, read pairs consistently, distinguish stamp from mark, identify ABA limits, and design a consistent metadata update protocol.

## 21. Key takeaways

- `AtomicStampedReference` stores a pair `(reference, int stamp)`; CAS checks both reference identity and stamp.
- `AtomicMarkableReference` stores a pair `(reference, boolean mark)`; CAS checks both reference identity and mark.
- Use `get(int[])` or `get(boolean[])` to read the state pair in one operation; do not combine two separate getters when a consistent snapshot is needed.
- The stamp is an application-managed version; it does not auto-increment and has `int` wrap-around limits.
- A mark is a single state bit, not a generation counter; `false → true → false` can recreate the old pair.
- StampedReference fits when consecutive generation transitions must be distinguished; MarkableReference fits logical state flags such as marking nodes.
- `attemptStamp` and `attemptMark` verify only the expected reference; use `compareAndSet` when old metadata must also be verified.
- Metadata helps detect ABA only when all update paths follow the same rules and old state pairs do not reappear within the CAS window.
- Atomic references do not lock the referenced object; immutable state simplifies visibility and reasoning.
- Marking a node does not mean the node has been unlinked from the structure; the algorithm must complete the required structural steps and cleanup.
- When only updating a single reference is needed, `AtomicReference` is simpler; add stamps/marks only when business semantics genuinely need metadata.

### Standard references

- [Java SE API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html)
- [Java SE API — AtomicMarkableReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicMarkableReference.html)
- [Java SE API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [Java SE API — java.util.concurrent.atomic package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
- [Java Language Specification — Section 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
