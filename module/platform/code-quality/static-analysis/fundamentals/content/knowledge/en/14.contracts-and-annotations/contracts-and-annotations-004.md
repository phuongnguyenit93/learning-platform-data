# Contracts for Invariants, Access Control, and Synchronization

## Learning objectives

A Java static analysis warning does not depend solely on a variable's value at a single line of code. The tool also needs to know **what conditions always hold on object state**, **who is permitted to read or write that state**, and **what mechanism prevents threads from accessing data unsafely**. These assumptions are commonly expressed through API design, contracts, and annotations.

In the **Contracts and Annotations** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this lesson connects object invariants, access permissions, Java synchronization, and the capabilities/limitations of static analyzers when reading source code or bytecode, detecting bugs, evaluating false positives, and integrating into the IDE, build, and CI.

After this lesson, you will be able to:

1. Distinguish a **state invariant** (*class/object invariant*) from an **immutable object**.
2. Write a **precondition – postcondition – invariant** contract for a Java class and identify when the invariant must be guaranteed.
3. Distinguish `private`/`public` access modifiers from **read/write resource permissions** and **business authorization**.
4. Design a class whose fields are protected by a consistent monitor/lock, avoiding *check-then-act* bugs and inconsistent reads.
5. Understand the practical meaning of annotations such as `@Immutable`, `@ThreadSafe`, and `@GuardedBy` and why they **do not automatically synchronize at runtime**.
6. Investigate warnings about races, nullness, state leaks, or invariant violations using CFG, aliasing, call graphs, and tool assumptions.

## 1. Four easily confused concepts

| Concept | Core question | Example |
| --- | --- | --- |
| **State invariant** (*invariant*) | What property must hold at points defined by the contract? | `0 <= used && used <= capacity` |
| **Immutable object** (*immutability*) | Can the object's observable state change after construction? | An object holding a `final int limit` and an unmodifiable list of strings |
| **Access permission** (*access/permission*) | Who is allowed to read, write, hold ownership, or invoke this operation? | `private` blocks direct access from other classes; API decides who can call `reserve` |
| **Synchronization** (*synchronization*) | How do threads coordinate to avoid data races and maintain atomicity/memory visibility? | `synchronized(lock)` guards every read/write of `used` |

A **mutable** object can still satisfy an invariant: a counter changes from 3 to 4 while remaining within valid bounds. Conversely, a `private final` field does not prove the entire object is immutable: that reference may point to a collection that can still be modified.

**Invariants do not replace locks.** Two threads checking the invariant and then writing can still violate it when operations interleave. **Locks do not automatically create invariants.** Code can hold the right lock yet use a buggy update formula, leaving state invalid.

## 2. Writing contracts as preconditions, postconditions, and invariants

Suppose a class manages capacity using `capacity` and `used`. The condition the class must maintain:

```text
Invariant I:
    capacity >= 0
    0 <= used <= capacity
```

The `reserve(amount)` method can be described by:

```text
Precondition P:
    amount > 0
    amount <= capacity - used

Operation:
    used := used + amount

Postcondition Q:
    used_after = used_before + amount
    0 <= used_after <= capacity
```

In Hoare notation, a normal contract can be envisioned as:

```text
{ I ∧ P } reserve(amount) { I ∧ Q }
```

Key ideas to understand:

- **Preconditions** describe the assumptions required before the operation. API design must specify what happens when they are not met: throwing an exception, returning a rejection result, or handling otherwise.
- **Postconditions** describe what is guaranteed after the operation **terminates normally**. Exceptional contracts may need to be described separately.
- **Invariants** describe a lasting property of an object, typically guaranteed at **valid observation points**: after the constructor, at public operation boundaries, or when releasing the lock protecting the invariant.

Not every intermediate state inside an operation needs to satisfy a multi-field invariant, **provided** that intermediate state cannot be observed by another thread through permitted access paths. However, if there are callbacks, overridden methods, `this` escaping from the constructor, or another thread observing without holding the lock, the assumption "nobody sees the intermediate state" may no longer hold.

### 2.1. An invariant is a property of state, not an annotation promise

For example, a class might contain a comment:

```java
// Intended invariant: 0 <= used && used <= capacity.
final class QuotaDraft {
    private final int capacity;
    private int used;

    QuotaDraft(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity");
        }
        this.capacity = capacity;
    }

    boolean reserve(int amount) {
        if (amount <= 0 || amount > capacity - used) {
            return false;
        }
        used += amount;
        return true;
    }
}
```

In **sequential** execution, `used` starts at 0; if all updates go solely through `reserve` and preserve the conditions above, the invariant is maintained. Yet `QuotaDraft` **is not thread-safe**: two threads can read the same `used` value, both pass the check, and both write. A comment about an invariant does not create an atomic operation.

## 3. Check-then-act example: preserving invariants across threads

Suppose `capacity = 1`, `used = 0`, and two threads simultaneously call `reserve(1)` on one instance.

| Hypothetical step | Thread A | Thread B |
| --- | --- | --- |
| 1 | Reads `used = 0`, computes 1 unit remaining | |
| 2 | | Reads `used = 0`, computes 1 unit remaining |
| 3 | Both checks allow the reservation | Both checks allow the reservation |
| 4 | Writes `used = 1` | |
| 5 | | Writes `used = 1` from computation on stale value |

The outcome can be that **both calls return `true`** even though only one unit of capacity existed. In this interleaving, final `used` is still 1, so `used <= capacity` **is not enough to detect the bug**: there is also an important business contract that each successful reservation consumes a **distinct** unit. This is a *lost update/check-then-act* bug, not merely a field exceeding its bound.

This code also creates unsynchronized conflicting accesses to `used`, i.e., a **data race** under the Java Memory Model when conflicting accesses occur from multiple threads without an appropriate happens-before relationship.

### 3.1. Protecting check and update with the same lock

One fix is to place the entire **check → write** sequence inside the same synchronized region:

```java
public final class Quota {
    private final Object lock = new Object();
    private final int capacity;
    private int used; // All reads/writes after constructor hold lock.

    public Quota(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity");
        }
        this.capacity = capacity;
        this.used = 0;
    }

    public boolean reserve(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount");
        }
        synchronized (lock) {
            if (amount > capacity - used) {
                return false;
            }
            used += amount;
            return true;
        }
    }

    public boolean release(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount");
        }
        synchronized (lock) {
            if (amount > used) {
                return false;
            }
            used -= amount;
            return true;
        }
    }

    public int used() {
        synchronized (lock) {
            return used;
        }
    }

    public int available() {
        synchronized (lock) {
            return capacity - used;
        }
    }
}
```

Correctness relies on explicit assumptions:

1. `capacity >= 0` is checked at object creation, and `capacity` never changes thereafter.
2. `used` starts at 0. Only valid managing methods modify it.
3. **Every** read/write of `used` after the constructor holds the same `lock` monitor.
4. `reserve` adds only when `amount <= capacity - used`; since `0 <= used <= capacity`, the addition never exceeds `capacity` and cannot overflow `int`. `release` subtracts only when `amount <= used`.
5. `this` is not published in the constructor, and no other unsynchronized path modifies `used`.

Consequence: two `reserve(1)` calls cannot both succeed when only one unit remains. All operations use the same lock, establishing a proper linear order between reserve/release operations on the same instance.

**Note:** `Quota` is **mutable yet thread-safe** within the described operational scope, **not immutable**. This is the core difference between a state invariant and an immutable object.

### 3.2. Why is the same lock needed even for reads?

Here is an incorrect modification:

```java
// Incorrect if writers protect used with lock.
int used() {
    return used; // Unsynchronized read, lacks visibility guarantees.
}
```

Even if all writers use `synchronized(lock)`, an unsynchronized reader can still create a data race and observe inconsistent state under the Java Memory Model. The "field guarded by lock" discipline must cover **all relevant access paths**, not only writers.

Exceptions may exist if the design uses additional sound mechanisms such as `volatile`, atomic variables, or immutable snapshots, provided the mixed model is proved correct. Never omit locks on a getter simply because "reading does not mutate."

## 4. How do annotations describe contracts?

Java includes annotations in the language, yet **Java SE does not ship a universal built-in set** of `@Immutable`, `@ThreadSafe`, and `@GuardedBy` with default synchronization checking. These names come from various libraries/analysis systems; package, retention, and tool recognition **depend on the annotation library and analyzer version**.

**Illustrative example requiring a dependency providing `GuardedBy`**:

```java
// Pseudocode: requires importing @GuardedBy from a library compatible with the analyzer.
final class AccountState {
    private final Object lock = new Object();

    @GuardedBy("lock")
    private int balance;

    int balance() {
        synchronized (lock) {
            return balance;
        }
    }

    void add(int amount) {
        synchronized (lock) {
            balance = Math.addExact(balance, amount);
        }
    }
}
```

The contract reads as: "accesses to field `balance` must occur while holding monitor `lock`." `Math.addExact` only guards against overflow; it **does not** replace the lock. The illustrative code intentionally leaves `amount`'s domain unconstrained; if business logic forbids negative values, a separate check is required.

The `@GuardedBy("lock")` annotation:

- **Does not automatically lock** the monitor at runtime.
- **Does not prevent external code from calling wrongly** without protective API design.
- Only helps the analysis tool **when it recognizes the annotation, resolves the lock expression, and models the relevant access paths**.
- Does not replace testing, proper state design, and sound synchronization policies.

### 4.1. Common annotations/concepts

| Annotation/concept | Expected contract | Usage caveats |
| --- | --- | --- |
| `@Immutable` | Externally observable state does not change after construction | Depends on library definition; must consider mutable fields, ownership, and publication |
| `@ThreadSafe` | API is safe when called concurrently per public contract | Only a commitment; implementation must genuinely satisfy it |
| `@NotThreadSafe` | Does not promise safety under concurrent access unless caller synchronizes externally | Does not mean every statement has a data race |
| `@GuardedBy("lock")` | Field/operation must only be used while holding the indicated lock | Tool must resolve `lock` accurately and understand `synchronized`/`Lock` |
| `@RequiresLock` / `@Holding` (system-dependent) | Caller must hold lock before calling helper | Names, syntax, and checking support vary |
| `@Nullable`/`@NonNull` contracts | Nullness constraints on parameters/returns/fields | Support and semantics depend on the annotation system |

Do not add an import by guessing and assume every tool will understand it. Similarly named annotation packages can come from different systems; check your project's **exact dependency, rule documentation, and how the analyzer handles annotations**.

### 4.2. Comments, annotations, runtime checks, static checks: four distinct layers

| Layer | Example | What actually happens |
| --- | --- | --- |
| **Comment/docs** | `// Guarded by lock` | Readers see a promise; JVM checks nothing |
| **Annotation** | `@GuardedBy("lock")` | Metadata for a configured framework/tool; does not enforce at runtime |
| **Runtime check** | `if (amount <= 0) throw ...` | Program actually checks the condition during execution |
| **Static analysis** | Rule warns on reading `balance` outside `synchronized` | Attempts to prove/check before execution within the model and rule scope |

Java `assert` can be disabled at runtime if assertions are not turned on; do not use it as the sole mechanism protecting untrusted input contracts or mandatory production conditions.

## 5. Object immutability is more than `final`

A properly immutable object does not allow **its observable state to change** after construction. This simplifies alias analysis and cross-thread sharing: if an object truly does not mutate, readers can read it without locking against writes to **that state**, provided the object was properly constructed and safely published.

### 5.1. Pitfall: a `final` reference to a mutable collection

```java
import java.util.List;

final class UnsafeTags {
    private final List<String> tags;

    UnsafeTags(List<String> tags) {
        this.tags = tags;
    }

    List<String> tags() {
        return tags;
    }
}
```

The `tags` field is `final`, yet:

1. The caller holds a reference to the passed-in list and can mutate it after the constructor.
2. Method `tags()` returns the exact same object directly; callers can call `add`/`clear` if the list supports it.
3. Therefore, the observable state of `UnsafeTags` can change. **`final` fixes the reference, not the mutability of the referenced object.**

### 5.2. One way to build an immutable class with suitable data

```java
import java.util.List;
import java.util.Objects;

public final class ImmutablePolicy {
    private final int limit;
    private final List<String> labels;

    public ImmutablePolicy(int limit, List<String> labels) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit");
        }
        this.limit = limit;
        this.labels = List.copyOf(Objects.requireNonNull(labels));
    }

    public int limit() {
        return limit;
    }

    public List<String> labels() {
        return labels;
    }
}
```

With Java 10+ and `List<String>`:

- `limit` is a `final` primitive.
- `List.copyOf` creates a **list disallowing mutation via the List API** and not reflecting structural changes to the source list. It rejects `null` elements.
- `String` elements are themselves immutable, so no hidden mutable elements require deep copying in this example.
- The class is `final` so no subclass can override methods to break the contract; the constructor does not leak `this` before completion.

Do not generalize that `List.copyOf` **deep-copies all elements**: if a collection contains mutable objects, mutating an element's state remains observable. For arrays, `Date`, `ByteBuffer`, or other mutable objects, **defensive copying** on input and output—or appropriate ownership/immutable representations—is required.

### 5.3. Immutability, confinement, and synchronization

| Object type | Who can write? | How safety is maintained |
| --- | --- | --- |
| Immutable, properly built | No observable state mutations after construction | Widely shared for reading; no lock needed to guard unchanging state |
| Mutable yet **thread-confined** | Only one thread has access throughout the relevant lifecycle | Lock may be unnecessary if confinement genuinely holds |
| Mutable and shared | Multiple threads can access | Use synchronization, atomic variables, sound lock-free design, or proper ownership transfer |
| Mutable, shared, improperly synchronized | Multiple threads read/write lacking happens-before | Risk of data races and broken invariants |

**Adding `@Immutable` does not make the JVM turn an object immutable.** The annotation is useful only if code follows the design, the tool recognizes it, and the contract is applied consistently.

## 6. Access permissions: three layers to distinguish

The phrase "access permission" in contracts can refer to **Java language visibility**, **state read/write permissions in an analysis model**, or **end-user business authorization**. These are three separate problems.

### 6.1. Java modifiers determine where code can call/access

| Modifier | Java language access scope (basic description) |
| --- | --- |
| `private` | Within the class / Java-permitted nest |
| No modifier (*package-private*) | Classes in the same package |
| `protected` | Same package and valid accesses from subclasses |
| `public` | Classes permitted to see the type/API per modules, packages, and related restrictions |

Modifiers help **encapsulate** state: a `private` field stops ordinary callers from writing `used` directly, forcing interaction through invariant-protecting APIs. Yet `private` **does not mean only one thread can use it**. Multiple threads can still invoke `public` methods on the same instance.

The Java module system, reflection, serialization/frameworks, native code, and module/runtime permissions can affect the actual access surface. Never treat a visibility modifier as an application's entire security policy.

### 6.2. Read/write permissions in an ownership model

Some static analyses or program logics use **ownership/permission** ideas:

- A reference holds **read permission** to a memory region but no write permission through it.
- **Exclusive write** permission to a memory region proves no other writer concurrently modifies it within the model.
- **Ownership transfer** changes which component is allowed to read/write and can rule out dangerous aliasing.
- A **lock permission** or guard contract stipulates an operation is valid only when a lock is held.

These are concepts of analysis/contract models, **not a general permission mechanism automatically enforced by the JVM on all Java references**. Java does not provide a built-in borrow checker like Rust. Specific libraries/analyzers may support custom ownership annotations or rules.

**Reading and writing are not equivalent:** multiple readers can concurrently observe immutable data, whereas a writer on mutable state may require exclusivity or proper synchronization with readers.

### 6.3. Permission to call an API is not end-user authorization

Example Java method:

```java
public void refund(String orderId) {
    // ...
}
```

Being `public` only means **Java code can call it under visibility rules**, not that **the end user is authorized to issue a refund**. Business authorization (RBAC/ABAC, checking principal/role/ownership) must be performed separately in the system. A documentation annotation about permissions is not a security mechanism without real enforcement.

When analyzing security risks, check both **whether call paths reach the sensitive API** and **whether authorization guards dominate the sink on all relevant paths**. Never substitute `synchronized`, `private`, or `@GuardedBy` for authorization checks.

## 7. Synchronization in Java and what analyzers need to know

### 7.1. `synchronized` creates mutual exclusion and happens-before boundaries

`synchronized(lock)` uses **the monitor of the exact `lock` object**. For threads adhering to the same monitor:

- At most one thread holds that monitor at a time.
- **Unlocking** a monitor has a **happens-before** relationship with a **subsequent lock on the same monitor** under the Java Memory Model.
- Reads/writes under the right lock can be ordered to preserve multi-field invariants if all relevant access paths follow the protocol.

`synchronized` on **two different lock objects** does not form the same protective region merely because both statements use the `synchronized` keyword. An analyzer must resolve exact **lock identity** and aliasing of the lock expression.

### 7.2. What does `volatile` guarantee and what does it not?

`volatile` supports visibility and memory ordering: a write to a volatile field happens-before a subsequent read of the same field per JMM rules. However, an increment using read–compute–write is still not an atomic compound operation:

```java
final class UnsafeVolatileCounter {
    private volatile int count;

    void increment() {
        count++; // Read, add, write: updates can be lost.
    }

    int get() {
        return count;
    }
}
```

Two threads can both read `count=0` and both write `count=1`, even though the field is volatile. If the goal is simply a single counter, `AtomicInteger.incrementAndGet()` provides a more suitable atomic increment, yet **still has `int` wraparound**; an additional policy is needed if the application must not overflow.

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    int incrementAndGet() {
        return count.incrementAndGet();
    }
}
```

A set of multiple fields with a coupled invariant (e.g., `used <= capacity`, or `debit + credit` needing consistency) may require a shared **coordination protocol** rather than merely replacing each field with an atomic variable.

### 7.3. Using `ReentrantLock` requires proper unlocking

If choosing the `Lock` API instead of monitors, a valid example is:

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    int incrementAndGet() {
        lock.lock();
        try {
            value = Math.addExact(value, 1);
            return value;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

The `finally` block ensures the lock is released after the body completes or throws an exception, provided acquiring the lock succeeded and the thread is not terminated by out-of-model mechanisms. A rule checking for missing `unlock` must distinguish success and exception paths; a rule checking `@GuardedBy` must know whether the tool understands `ReentrantLock` in addition to `synchronized`.

**Distinction to note:** `Math.addExact` can throw `ArithmeticException` on overflow, yet thanks to `finally` the lock is still released. This is an example where exception contracts and synchronization must be considered together.

## 8. Multi-field invariants and consistent snapshots

Suppose two fields together describe one state:

```java
final class Position {
    private final Object lock = new Object();
    private int x;
    private int y;

    void move(int newX, int newY) {
        synchronized (lock) {
            x = newX;
            y = newY;
        }
    }

    int[] snapshot() {
        synchronized (lock) {
            return new int[] {x, y};
        }
    }
}
```

If `move` is designed to update the coordinate pair as a single state unit, `snapshot` must capture **both values in the same synchronized region**. Two separate getters, even if each holds the lock individually, can return `x` and `y` from **two different instants** when called sequentially by a caller:

```text
Thread A: readX() -> x at time 1
Thread B: move(...) -> updates both
Thread A: readY() -> y at time 2
```

There is not necessarily a data race in the locked-getter example, yet the pair assembled from two calls **is not an atomic snapshot**. A static analyzer checking multi-field invariants needs to understand operation boundaries and observation contracts, not only verify that "every field has a lock."

### 8.1. Locking multiple objects and deadlocks

If a transfer operation must hold locks on two accounts, differing lock orders across two threads can cause a **deadlock**:

```text
Thread A holds lock(A), waits for lock(B)
Thread B holds lock(B), waits for lock(A)
```

A useful contract may mandate a **global lock ordering** and forbid acquiring locks in reverse order. Other approaches include designs that reduce shared state, a single lock for the aggregate operation, or a `tryLock` protocol that handles failure carefully.

Even when every field has accurate `@GuardedBy`, that annotation **does not by itself prove freedom from deadlock**. Each rule analyzes distinct properties: data races, lock ordering, deadlocks, resource management, and liveness are separate problems.

## 9. When can a static analyzer check contracts?

Some rules work primarily from **code structure**: whether a method enters `synchronized`, reads a field outside a lock, reassigns a field meant to be immutable, or returns a reference to a mutable collection.

Other rules require **data flow** and **interprocedural analysis**:

- **Nullness:** do paths entering the method guarantee the parameter is non-null before dereference?
- **Object invariants:** do update paths preserve `0 <= used <= capacity`? Can Java integer overflow occur?
- **Ownership/aliasing:** can a reference escape the class/constructor? Are there other writers via aliases?
- **Lockset:** is the right lock held at every read/write of a field?
- **Taint/authorization:** can sensitive data reach a sink via an unauthorized path? Do authorization guards dominate the sink?
- **Call graph:** for virtual calls, could any implementation violate the contract?

To establish "all paths comply with the contract," an analyzer must solve the problem within **the scope and model** it supports. Annotations do not guarantee the analyzer inspected all thread interleavings or every call target.

### 9.1. Table of sample warnings and evidence

| Hypothetical warning | What to inspect | When it may be a real bug? | When it may be a false positive? |
| --- | --- | --- | --- |
| `Access to guarded field outside lock` | Which field, which lock, which read/write, which call path | Real path reads/writes without the protocol's lock | Tool fails to see lock already held by caller or lock alias |
| `Mutable state exposed` | Does getter directly return a mutable collection/array? | Caller can mutate representation and break invariant | Returned object is genuinely immutable or exclusive ownership is proved |
| `Unsafe publication` | Does object escape before construction completes, or how is it passed across threads? | Incomplete construction state can be observed | Analyzer assumes escape at an API that actually retains no reference |
| `Race on field` | Conflicting accesses, happens-before, object and thread identity | Two threads can access concurrently lacking proper synchronization | Field is actually thread-confined, yet tool conflates contexts |
| `Possible invariant violation` | Writes, guards, integer overflow, call side effects | Some input/schedule breaks the invariant | Overly coarse numeric domain, aliasing, or summary introduces spurious states |

A warning can be concluded as a false positive only after **proving the path suspected by the tool is infeasible within the relevant scope**. Never suppress merely because a field has an annotation that "looks right."

### 9.2. Causes of false negatives

An analyzer can miss violations if it:

- Assumes `@ThreadSafe` or `@Immutable` **is already enforced**, skipping checks on the implementation.
- Trusts `@GuardedBy` while missing an access path through reflection, callbacks, other methods, or libraries.
- Misses an interface implementation in the call graph.
- Uses a wrong summary for a callee with side effects or one that can leak `this`.
- Treats `volatile++` as an atomic increment or forgets Java overflow/exception conditions.
- Analyzes only a single thread, ignoring cross-thread interactions when the rule must consider concurrency.

A conservative model often trades off extra warnings; conversely, overly optimistic annotation assumptions or missing call targets can lose real bug paths.

## 10. Practical scenario: evaluating a lock warning

Suppose a pull request contains:

```java
final class Metrics {
    private final Object lock = new Object();
    private int hits;

    void record() {
        synchronized (lock) {
            hits++;
        }
    }

    int count() {
        return hits; // Read without holding lock.
    }
}
```

An analysis tool reports that `hits` may be accessed inconsistently with the protocol. Investigation workflow:

1. **Identify shared data.** Can `hits` be accessed from multiple threads on the same instance?
2. **Find write paths.** `record()` writes inside `synchronized(lock)`.
3. **Find read paths.** `count()` reads `hits` without holding the lock and without `volatile`/atomic mechanisms.
4. **Check model assumptions.** If `Metrics` can be shared across threads, there are conflicting accesses without an appropriate happens-before relation.
5. **Evaluate:** in an object-sharing model, the warning is well-founded; fix `count()` by reading under the same lock or using an appropriate atomic design. If the instance is genuinely always thread-confined, evidence of confinement is needed rather than mere assertion.

Fixed getter version:

```java
int count() {
    synchronized (lock) {
        return hits;
    }
}
```

Things that still require attention:

- `hits++` can **overflow `int`**, and if that is a business concern an arithmetic policy is needed; the lock does not prevent overflow.
- If any other code writes `hits` outside the lock, the contract is still violated.
- If switching to `AtomicInteger`, update all access sites consistently rather than mixing raw fields and atomic objects haphazardly.
- If the tool does not analyze `synchronized` statements outside the callee or fails to understand lock aliases, verify the warning's origin before concluding.

## 11. Complementary tests for state contracts

JUnit 5 example for `Quota` (part sequential testing, part concurrency testing):

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class QuotaTest {
    @Test
    void preservesCapacityInvariant() {
        Quota quota = new Quota(2);
        assertTrue(quota.reserve(1));
        assertTrue(quota.reserve(1));
        assertFalse(quota.reserve(1));
        assertEquals(2, quota.used());
        assertEquals(0, quota.available());
        assertTrue(quota.release(1));
        assertEquals(1, quota.used());
    }

    @Test
    void atMostOneConcurrentReservationSucceeds() throws Exception {
        Quota quota = new Quota(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        try {
            Callable<Boolean> task = () -> {
                start.await();
                return quota.reserve(1);
            };
            Future<Boolean> one = pool.submit(task);
            Future<Boolean> two = pool.submit(task);
            start.countDown();
            int successes = (one.get() ? 1 : 0) + (two.get() ? 1 : 0);
            assertEquals(1, successes);
            assertEquals(1, quota.used());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Multithreaded tests help expose certain bugs yet **do not enumerate all scheduler interleavings**. They do not by themselves prove a class thread-safe. To strengthen confidence, examine invariants, lock protocols, exception cases, and all access paths; stress tests, race detectors, or model checking can be added depending on the properties to verify.

In this lesson, the code snippets are examples for learners to run themselves; **builds, tests, or Content QA have not been executed** at documentation-authoring time.

## 12. Workflow for introducing contracts into a Java project

1. **Write testable invariants.** For example `0 <= used <= capacity`, not merely "data is always valid."
2. **Specify API boundaries.** Which methods mutate state, which are read-only, what input conditions apply, and which exceptions are permitted?
3. **Determine ownership and escape possibilities.** Can mutable objects have aliases kept by callers or be shared to other threads?
4. **Choose a state strategy.** Immutable snapshots, thread confinement, a single monitor, `ReentrantLock`, atomic variables, or suitable concurrent structures.
5. **Encode contracts in code.** Use modifiers, constructor validation, defensive copies, comments, and analyzer-supported annotations; never add annotations solely to silence warnings.
6. **Check all accesses.** Do reads, writes, iterators, callbacks, getters, inherited methods, and interprocedural calls follow the same protocol?
7. **Check contracts under exceptions.** If a method throws mid-way, can invariants be left in an observable broken state? Is `Lock` unlocked in `finally`?
8. **Verify in IDE/build/CI.** Record rule IDs, source vs. bytecode analysis, classpath, annotation and tool versions, and scanned scope.
9. **Triage warnings using feasible paths.** Inspect CFG, side effects, aliasing, call graph, and lock identity; distinguish real risks from imprecise approximations.
10. **Maintain contracts during refactoring.** When changing collections, public APIs, implementation classes, locking, or dependencies, rerun rules and update documentation/annotations.

### Code review checklist

| Question | Good signal |
| --- | --- |
| Is the invariant stated concretely enough? | Clear conditions and corresponding boundary tests/checks |
| Is there any state-mutating path bypassing guards? | No; every write is controlled |
| Is a mutable field exposed via a getter? | No, or explicit ownership/defensive copy exists |
| Does the same lock protect all required accesses? | Yes, including getters and exception paths |
| Is `volatile` misused instead of atomicity? | No; check-then-act is protected |
| Are annotations understood and checked by the analyzer? | Evidence in tooling/config, not merely present in source |
| Are multiple locks interacting? | Lock ordering rules or deadlock-avoidance protocol exists |
| Do suppressed warnings have a counter-proof? | Documented path and scope of proof |

## 13. Self-check

**Question 1.** Does the invariant `0 <= used <= capacity` mean `QuotaDraft` is thread-safe?

**Answer:** No. Although the invariant holds during sequential execution, two threads can both pass the check and both return `true` for the same remaining capacity if the check–write sequence is not atomic.

**Question 2.** Does `private final List<String> tags` always guarantee immutability?

**Answer:** No. `final` only prevents reassigning the field reference. If the list is mutable and exposed or has external aliases, its contents can still change.

**Question 3.** Does `@GuardedBy("lock")` automatically add `synchronized(lock)` when the JVM executes?

**Answer:** No. It is metadata/a contract for humans or supporting tools to check. Code must actually use the lock.

**Question 4.** Why can locking `reserve` while leaving `used()` unlocked be wrong?

**Answer:** Reading outside the monitor does not follow the same protocol as writing, creating data races and lacking visibility guarantees. The right lock must be used on all relevant accesses unless an equivalent design is proved sound.

**Question 5.** Does a `public void refund(...)` method automatically ensure the user is authorized to issue a refund?

**Answer:** No. `public` is Java-level visibility; business authorization must be checked by an appropriate mechanism in the system.

**Question 6.** Why can `volatile int count; count++;` lose updates?

**Answer:** Incrementing consists of read–add–write, not an atomic operation. `volatile` provides visibility/ordering but does not make the compound sequence atomic; locks or `AtomicInteger` can be used as required.

**Question 7.** Do two individually `synchronized` getters always yield an atomic snapshot of two fields?

**Answer:** No. Between calling the first getter and the second getter, a writer can interleave. Capture both values within a single synchronized region if a consistent snapshot is required.

**Question 8.** Do two `synchronized` methods locking on **two different objects** create shared mutual exclusion?

**Answer:** No. They must hold the same monitor or use another sound synchronization protocol. An analyzer must identify lock identity, not just search for the `synchronized` keyword.

**Question 9.** A static analyzer reports a field read outside a lock. What could make that warning a false positive?

**Answer:** The tool may not know the caller already holds the right monitor, may confuse lock aliases, or may miss thread-confinement evidence. Those facts must be proved on all relevant paths; an annotation alone is not enough.

**Question 10.** Why might replacing all accesses of a field with `AtomicInteger` fail to maintain an invariant involving **two** fields?

**Answer:** Atomic operations on individual fields do not create a transaction updating **the pair together**. Multi-field invariants require an appropriate coordination or snapshot protocol.

## Key takeaways

- An **invariant** is a property that must be maintained at specified boundaries; **immutable** means observable state does not change after construction. A mutable object can still be thread-safe.
- **Encapsulation and access modifiers** restrict data-modification paths, yet do not replace authorization or synchronization.
- **`@Immutable`, `@ThreadSafe`, and `@GuardedBy` are commitments for tools/ecosystems**, not automatic locking, copying, or verification in Java SE.
- **The right lock must protect the entire protocol**, including check–write, reads, and exception paths. `volatile` does not make `x++` atomic.
- In Java static analysis, always link **invariant → access/ownership → aliasing and lock identity → call paths/CFG → warning**, then verify with models and execution evidence before fixing or suppressing.
