# The ABA Problem in Reference Comparisons

## 1. What is the ABA problem?

In concurrent programming, a thread may read a reference and then pause. Meanwhile, another thread changes the state multiple times. When the first thread resumes, the current value may be identical to the value it originally read, even though the state went through intermediate changes.

This change pattern is commonly called **ABA**:

~~~text
Giá trị ban đầu: A
Luồng khác đổi:  A -> B
Luồng khác đổi:  B -> A
Luồng đầu đọc lại: vẫn thấy A
~~~

If the first thread only checks "is the current value still A?" and uses CAS to replace A with C, the operation can succeed. CAS only sees that the current reference matches the expected reference; it does not know the value previously passed through B.

ABA is not always a bug. If the only thing you need to know is whether the current reference is the exact same object A, returning to A may be acceptable. It becomes a problem when intermediate changes carry business significance or invalidate data the first thread already read.

## 2. What does CAS on AtomicReference compare?

`AtomicReference<V>` provides `compareAndSet(expected, update)`. The method replaces the reference only if the current value matches the expected reference by **identity**, meaning the same object reference (`==`), not merely equal according to `equals()`.

Example:

~~~java
Object a = new Object();
Object b = new Object();

AtomicReference<Object> reference =
        new AtomicReference<Object>(a);

boolean changed = reference.compareAndSet(a, b);
System.out.println(changed); // true
~~~

If a map or object has `equals()` returning `true` for two distinct objects, that does not mean `AtomicReference`'s CAS treats them as the same reference.

This matters when analyzing ABA: the A → B → A sequence must return to **the exact original reference A** for CAS expecting A to succeed by identity.

## 3. A single CAS can accept a state that already changed

Consider a reference initially pointing to object A. Thread T1 reads A and pauses. Thread T2 replaces A with B, and then replaces B back with the exact same A. When T1 resumes, CAS from A to C succeeds even though two updates occurred.

~~~text
Thread T1                         Thread T2
---------                         ---------
expected = reference.get() // A
                                  CAS(A -> B)
                                  CAS(B -> A)
CAS(expected A -> C)
  thành công vì reference hiện là A
~~~

CAS fulfilled its exact contract: at the moment of CAS, the current reference equals expected. The problem lies in the fact that T1's algorithm needed to know the change history, yet only checked the current value.

If state A after returning no longer carries the same meaning as the original A, allowing CAS to succeed can break the algorithm.

## 4. Example reproducing ABA with AtomicReference

The following example illustrates the A → B → A sequence before T1 executes CAS:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public class AbaWithAtomicReference {
    public static void main(String[] args) {
        Object a = new Object();
        Object b = new Object();
        Object c = new Object();

        AtomicReference<Object> reference =
                new AtomicReference<Object>(a);

        // T1 đọc tham chiếu A và giữ snapshot.
        Object expected = reference.get();

        // T2 thay đổi A -> B -> A.
        reference.compareAndSet(a, b);
        reference.compareAndSet(b, a);

        // T1 tiếp tục. CAS thành công dù đã có thay đổi trung gian.
        boolean accepted = reference.compareAndSet(expected, c);

        System.out.println(accepted); // true
        System.out.println(reference.get() == c); // true
    }
}
~~~

The example runs sequentially to make semantics clear without needing a random race. In a real application, T1's and T2's steps occur on different threads and can be coordinated with latches/barriers.

The point to observe is not that CAS has a bug. CAS worked properly. The algorithm needs additional version information if A after a change cycle must not be treated as the original A.

## 5. When does ABA cause real bugs?

ABA matters when an algorithm relies on the assumption that if the current reference equals the read reference, the related structure or ownership has not changed.

Examples:

- Lock-free stack: a node is popped from the stack and later pushed back; another thread uses a stale `next` pointer to update `head`.
- Free list or object pool: an object is taken out, reused, and returned to the list.
- Resource state: a handle transitions from `AVAILABLE` to `IN_USE` and back to `AVAILABLE`, but the ownership generation has changed.
- Registry or cache: a mapping is deleted and recreated with the same object reference while an old operation is still pending.
- Algorithms managing nodes or descriptors: a reference returns to the same object while its contents or role have changed.

Conversely, if objects are immutable, not reused in a way that alters semantics, and the algorithm only cares about current identity, ABA may not affect correctness.

The question to ask is: **"Does 'same reference' mean 'same state version and same ownership' in this algorithm?"**

## 6. Classic example: head of a lock-free stack

Suppose a stack has the following nodes:

~~~text
head
 |
 v
 A -> B -> C
~~~

Thread T1 starts popping:

1. T1 reads `head = A`.
2. T1 reads A's `next` as `B`.
3. T1 pauses before CASing `head` from `A` to `B`.

Meanwhile, T2 executes:

1. Pops A, `head` becomes `B`.
2. Pops B, `head` becomes `C`.
3. Pushes the exact same node A back onto the stack; `A.next` is set to `C`, and `head` becomes `A`.

Current state:

~~~text
head
 |
 v
 A -> C
~~~

T1 resumes CAS with expected `head = A` and update `= B` read earlier. Because `head` is currently still the exact object A, CAS succeeds:

~~~text
head
 |
 v
 B -> C
~~~

Node B was already popped and processed earlier by T2, yet is resurrected onto the stack by T1. The algorithm brought back a node that no longer belonged to the state T1 originally observed.

This example shows why comparing only the `head` reference is insufficient if nodes can be removed and reused. One way to handle this is attaching a version to `head` and incrementing the version after each change.

## 7. Garbage Collection does not automatically eliminate logical ABA

Java has a garbage collector, so many risks related to manual memory deallocation in C/C++ algorithms do not appear in the same way. However, GC **does not eliminate ABA at the logical level**.

In the stack example:

- T1 still holds references to A and B that it read.
- Because live references remain, GC does not reclaim those objects.
- T2 can put the exact same object A back into the structure.
- T1 sees `head` is A again and CAS can still succeed.

Therefore, ABA in Java is not necessarily an old memory address reallocated by an allocator after `free`. It can be the exact same live object detached and reattached to the structure.

GC manages memory lifecycle, but it does not record state transition history for CAS.

## 8. Solution 1: AtomicStampedReference

`AtomicStampedReference<V>` pairs an integer stamp with a reference. CAS checks simultaneously:

- Whether the current reference is identical to the expected reference.
- Whether the current stamp equals the expected stamp.

Main signature:

~~~java
boolean compareAndSet(
        V expectedReference,
        V newReference,
        int expectedStamp,
        int newStamp
);
~~~

When every reference change increments the stamp, the A → B → A sequence will have a different stamp from the initial one. A thread holding an old snapshot cannot succeed with CAS merely because the reference returned to A.

Example:

~~~java
import java.util.concurrent.atomic.AtomicStampedReference;

Object a = new Object();
Object b = new Object();
Object c = new Object();

AtomicStampedReference<Object> reference =
        new AtomicStampedReference<Object>(a, 0);

int[] stampHolder = new int[1];

// T1 đọc cả tham chiếu và stamp trong cùng snapshot.
Object expectedReference = reference.get(stampHolder);
int expectedStamp = stampHolder[0];

// T2 thay A -> B -> A và tăng stamp mỗi lần.
reference.compareAndSet(a, b, 0, 1);
reference.compareAndSet(b, a, 1, 2);

// T1 dùng snapshot cũ: reference A nhưng stamp 0.
boolean accepted = reference.compareAndSet(
        expectedReference,
        c,
        expectedStamp,
        expectedStamp + 1
);

System.out.println(accepted); // false
~~~

The final CAS fails because the reference returned to A, yet the current stamp is 2, no longer matching the stamp 0 that T1 read.

## 9. Reading reference and stamp consistently

Do not read the reference and stamp via two independent calls and assume they belong to the same state:

~~~java
Object ref = atomic.getReference();
int stamp = atomic.getStamp();
~~~

Another thread can change the pair of values between the two reads. The snapshot could pair the reference from one version with the stamp from another version.

Use the `get(int[] stampHolder)` overload to retrieve the reference and record the corresponding stamp in the same read:

~~~java
int[] stampHolder = new int[1];
Object currentReference = atomic.get(stampHolder);
int currentStamp = stampHolder[0];
~~~

Then use this exact snapshot pair as the expected values for `compareAndSet`.

The stamp does not auto-increment. The application must choose the new stamp and pass it to every operation changing the reference/stamp pair. If any update path replaces only the reference while keeping the stamp unchanged, ABA protection can be broken.

## 10. Stamps must be updated under a consistent protocol

A common rule is incrementing the stamp whenever the state changes:

~~~java
int[] holder = new int[1];
Object current = reference.get(holder);
int currentStamp = holder[0];

Object next = createNextValue(current);

boolean changed = reference.compareAndSet(
        current,
        next,
        currentStamp,
        currentStamp + 1
);
~~~

If CAS fails, re-read both the reference and stamp, compute the new state, and retry per the algorithm.

Do not do the following:

- Read an old reference and fetch the stamp later.
- Increment the stamp on some update paths while forgetting other paths.
- Reuse an old stamp for a new state.
- Assume the stamp is an exact update count if multiple code paths do not follow the protocol.

Because the stamp is an `int`, it can wrap around after sufficiently many increments. In practice, the window where ABA hits the exact same wrapped stamp value is very small, but architecturally an `int` stamp should not be treated as an unbounded version. If long-lived versioning is needed, consider an immutable holder with a `long` version or a versioning mechanism suited to the business domain.

## 11. Solution 2: AtomicMarkableReference

`AtomicMarkableReference<V>` pairs a boolean mark bit with a reference. It fits when an algorithm only needs to distinguish marked vs. unmarked states, such as whether a node has been logically deleted.

~~~java
import java.util.concurrent.atomic.AtomicMarkableReference;

Object node = new Object();

AtomicMarkableReference<Object> reference =
        new AtomicMarkableReference<Object>(node, false);

boolean[] markHolder = new boolean[1];
Object current = reference.get(markHolder);
boolean marked = markHolder[0];

boolean changed = reference.compareAndSet(
        current,
        null,
        marked,
        true
);
~~~

CAS checks both the reference and the mark. If the mark changed, CAS with the old mark fails even if the reference is still the same object.

Comparison:

| Mechanism | Metadata accompanying reference | Suitable when |
| --- | --- | --- |
| AtomicReference | No extra metadata | Only comparing current identity is needed |
| AtomicStampedReference | `int` stamp | Multiple change versions must be distinguished |
| AtomicMarkableReference | One `boolean` bit | Only marked/unmarked state is needed |

MarkableReference is not a version counter. If the state transitions `false → true → false`, the mark also returns to its initial value. Thus, it is insufficient to detect arbitrary ABA sequences; use a stamped reference when multiple generations must be distinguished.

## 12. Solution 3: referencing an immutable holder with a version

Another design approach is encapsulating data and version inside a single immutable object, and then using `AtomicReference` to replace the entire holder.

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class VersionedValue<T> {
    final T value;
    final long version;

    VersionedValue(T value, long version) {
        this.value = value;
        this.version = version;
    }
}

AtomicReference<VersionedValue<String>> state =
        new AtomicReference<VersionedValue<String>>(
                new VersionedValue<String>("A", 0L)
        );

while (true) {
    VersionedValue<String> current = state.get();

    VersionedValue<String> next =
            new VersionedValue<String>(
                    computeNext(current.value),
                    current.version + 1L
            );

    if (state.compareAndSet(current, next)) {
        break;
    }
}
~~~

Each update creates a new holder. `AtomicReference`'s CAS compares the holder's identity; if another thread replaces the holder and later brings the business value back to `"A"` with a new holder, the holder reference is no longer the old object.

This approach binds data and version into a single snapshot. It also lets readers obtain a consistent value/version pair with a single `get()` call.

Notes:

- The holder must be immutable; do not modify fields after publication.
- Do not reuse old holders.
- A `long` version still has a bound and can overflow in theory.
- CAS loops can retry; computation inside the loop should be pure or safe on repeated runs.
- If state requires many complex invariants, a `Lock` may be easier to understand and control.

## 13. Choosing a handling strategy by state semantics

Not every AtomicReference needs a stamp. Before adding ABA protection, determine whether returning to the same reference changes the meaning of the operation.

| Situation | Approach |
| --- | --- |
| Only need to know if current reference is the expected object | AtomicReference may suffice |
| Nodes can be removed from a structure and reused | Consider AtomicStampedReference or a versioned algorithm |
| Only need to mark a node as logically deleted | AtomicMarkableReference may fit |
| Need consistent reads of payload and version | Immutable holder + AtomicReference |
| Updates involve multiple objects and multiple invariants | Lock or transaction may be simpler |
| Resource has explicit lifecycle/ownership | Add a generation/token to the handle and verify on update |

Do not add stamps just to complicate code. Use them when change history affects correctness, ownership, or data lifecycle.

## 14. Controlled ABA testing with latches

Race conditions are hard to reproduce by simply running threads and hoping the scheduler creates the exact ordering. `CountDownLatch` can be used to coordinate:

1. T1 reads A and signals readiness.
2. T2 waits for T1 to finish reading, performs A → B → A.
3. T2 signals completion of the change cycle.
4. T1 resumes CAS with the initial snapshot.

Illustration code with `AtomicReference`:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;

public class ControlledAbaDemo {
    public static void main(String[] args) throws InterruptedException {
        final Object a = new Object();
        final Object b = new Object();
        final Object c = new Object();

        final AtomicReference<Object> reference =
                new AtomicReference<Object>(a);

        final CountDownLatch observed = new CountDownLatch(1);
        final CountDownLatch cycleComplete = new CountDownLatch(1);

        Thread first = new Thread(new Runnable() {
            @Override
            public void run() {
                Object expected = reference.get();
                observed.countDown();

                try {
                    cycleComplete.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }

                boolean changed = reference.compareAndSet(expected, c);
                System.out.println("CAS sau ABA: " + changed);
            }
        });

        Thread second = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    observed.await();
                    reference.compareAndSet(a, b);
                    reference.compareAndSet(b, a);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } finally {
                    cycleComplete.countDown();
                }
            }
        });

        first.start();
        second.start();
        first.join();
        second.join();
    }
}
~~~

With `AtomicReference`, the final CAS result can be `true` because the reference returned to the exact same `a`. You can replace it with `AtomicStampedReference` and increment the stamp on the two updates; then CAS using the old stamp must fail.

Latches only coordinate order in tests. They do not solve ABA in production algorithms.

## 15. Limits and design considerations

Several points to keep in mind when applying solutions:

- **The stamp must increment on every relevant change.** An update path skipping the stamp defeats the protection.
- **Stamps are finite.** `AtomicStampedReference` uses `int`; if long-lived versioning is needed, design a separate version and evaluate overflow possibility.
- **Marks have only one bit.** They distinguish marked/unmarked, not generation counts.
- **Immutable holders must truly be immutable.** If a holder contains a mutable object modified externally, the snapshot can still change.
- **CAS loops can retry.** Do not put non-idempotent side effects inside computation that can run multiple times.
- **CAS does not replace every lock.** When multiple states must be updated or waiting on conditions is required, `Lock`/`Condition` may be more appropriate.
- **GC does not solve logical ABA.** Objects can remain alive and be reused inside the structure.
- **Not every ABA causes a bug.** Add ABA protection only when the algorithm needs to detect intermediate changes.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking CAS checks change history | CAS checks only the current state at operation time | Attach a stamp/version if history matters |
| Thinking `equals` decides `AtomicReference` CAS | CAS compares reference identity | Use the exact object reference and understand semantics |
| Thinking GC eliminates ABA | Objects can stay alive and be reused | Analyze logical state cycles |
| Using `AtomicMarkableReference` as a version counter | `false → true → false` returns to the old mark | Use `AtomicStampedReference` or a separate version |
| Incrementing stamp on only some update paths | ABA can still slip through paths that skip stamp increments | Standardize all reference/stamp pair updates |
| Reading reference and stamp separately | Snapshot may combine two different versions | Use `get(stampHolder)` |
| Ignoring stamp overflow | Stamp values can repeat after enough updates | Evaluate lifecycle; use an appropriate version holder |
| Reusing mutable holders | Internal state can change while identity stays unchanged | Use immutable holders and create new objects |
| Retrying CAS loop with repeated side effects | Side effects can execute multiple times | Keep loop pure, run side effects after CAS succeeds |
| Adding stamped reference to every variable | Unnecessary complexity | Protect against ABA only when invariants require it |

## 17. Practice exercises

**Exercise 1 — Observing A → B → A.** Create three objects A, B, C and an `AtomicReference` initially pointing to A. Hold snapshot A, perform A → B → A, and then CAS the snapshot to C. Explain why CAS succeeds.

**Exercise 2 — Comparing with AtomicStampedReference.** Repeat Exercise 1 using `AtomicStampedReference`. Increment the stamp on each change and verify that CAS using the old stamp fails.

**Exercise 3 — AtomicMarkableReference.** Create a reference with mark `false`, change mark to `true`, and try CAS with mark `false`. Then transition `true → false` and analyze why a mark cannot replace a version counter.

**Exercise 4 — Stack ABA.** Draw the execution schedule of two threads on stack A → B → C. Have T1 read A and next B, and T2 pop A/B then push A back onto the stack. Explain why CASing `head` A → B can bring the already-processed node B back.

**Exercise 5 — Versioned holder.** Write an immutable class holding `value` and `version`, stored in an `AtomicReference`. Have multiple threads update concurrently; handle CAS failure by reading the new snapshot and recomputing.

**Exercise 6 — Latch-controlled test.** Use `CountDownLatch` to precisely coordinate when T1 reads the reference and T2 completes A → B → A. Run both `AtomicReference` and `AtomicStampedReference` versions to compare.

**Exercise 7 — Choosing a mechanism.** For the cases of a counter, reusable lock-free nodes, marked/unmarked state, and updating multiple business fields, choose `AtomicReference`, `AtomicStampedReference`, `AtomicMarkableReference`, an immutable holder, or `Lock`. Explain the invariant each choice protects.

## 18. Takeaways

- ABA is the change sequence A → B → A: the current value matches the old snapshot even though intermediate changes occurred.
- `AtomicReference` CAS compares reference identity at update time; it does not remember history.
- ABA only causes bugs when the algorithm needs to distinguish versions or ownership, not every time a reference returning to A is dangerous.
- `AtomicStampedReference` pairs a stamp with a reference; read the pair with `get(stampHolder)` and increment the stamp consistently on all update paths.
- `AtomicMarkableReference` suits a single state bit, not a replacement for a version counter.
- An immutable holder containing value and version can be swapped via `AtomicReference` to create consistent snapshots.
- Garbage collection does not eliminate logical ABA because live objects can still be detached and reinserted into a structure.
- Stamps are bounded and can overflow; design versioning around the actual lifecycle of the state.
- CAS loops can retry, so do not put non-repeatable side effects inside the computation.
- Use stamped/versioned state when invariants require detecting intermediate changes; if coordinating multiple complex states, a `Lock` can be easier to understand.
