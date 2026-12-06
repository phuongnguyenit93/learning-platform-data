# AtomicReference and Atomic Reference Updates

## 1. What problem does AtomicReference solve?

A multithreaded application sometimes needs to replace a shared reference atomically: publishing new configuration, replacing cache state, installing a single handler, or transitioning an object's state. If separate read and write operations are used, two threads can both read the old value and overwrite each other's result.

`AtomicReference<V>` provides a cell holding a reference that can be read, written, and updated with atomic operations. Operations such as `compareAndSet` allow a thread to update only when the current value is still the same as the value it observed.

For example, only one thread is allowed to install a handler if the reference cell is empty:

```java
AtomicReference<Handler> handlerRef =
        new AtomicReference<Handler>();

boolean installed = handlerRef.compareAndSet(null, new Handler());
```

If multiple threads execute concurrently, only one operation can change the reference from `null` to its handler; the remaining threads receive `false` and can use the already installed handler.

`AtomicReference` belongs to `java.util.concurrent.atomic`, was introduced in Java 5, and remains the standard API in modern Java. It is useful when the unit of update is **a single reference**. It does not automatically make the referenced object thread-safe, nor does it replace transactions across multiple independent variables.

## 2. Initialization and basic operations

An AtomicReference can be created with an initial value or left containing `null`:

```java
AtomicReference<String> name =
        new AtomicReference<String>("initial");

AtomicReference<Config> configRef =
        new AtomicReference<Config>();

String current = name.get();
name.set("updated");

String previous = name.getAndSet("replacement");
```

Commonly used methods:

| Method | Meaning |
|---|---|
| `get()` | Read the current reference |
| `set(value)` | Write a new reference |
| `getAndSet(value)` | Replace the reference and return the old reference |
| `compareAndSet(expected, update)` | Update only if the current reference is identical to expected |
| `updateAndGet(function)` | Compute and publish a new value, returning the new value |
| `getAndUpdate(function)` | Compute and publish a new value, returning the old value |
| `accumulateAndGet(value, function)` | Combine the current value with an input value |

`get()` and `set()` are suitable when only reading/writing a reference is needed. When conditioning an update on the read value is required, use CAS or atomic update functions.

## 3. compareAndSet: conditional update

General signature:

```java
boolean compareAndSet(V expectedValue, V newValue)
```

The method compares the current reference with `expectedValue`. If they are the same reference, updating to `newValue` is performed atomically and returns `true`; otherwise, the reference does not change and the method returns `false`.

A very important point: **AtomicReference compares reference identity, without calling `equals()` to compare object contents.**

```java
String expected = new String("ready");
String another = new String("ready");

AtomicReference<String> ref =
        new AtomicReference<String>(expected);

System.out.println(expected.equals(another)); // true
System.out.println(ref.compareAndSet(another, "done")); // false
System.out.println(ref.compareAndSet(expected, "done")); // true
```

The two strings have equal contents but are two different objects. CAS requires the exact observed reference, so comparing against `another` fails.

If business logic wants value-based comparison, read the reference, inspect its contents, create a new state, and CAS using the exact reference that was read. Do not replace identity CAS with `equals` followed by a separate write, because between checking and writing another thread may change the state.

## 4. Why can reading then calling set lose updates?

Suppose a reference holds configuration state and two threads modify it concurrently:

```java
Config current = configRef.get();
Config updated = current.withFeature("audit", true);
configRef.set(updated);
```

If two threads read the same `current` object, each thread creates a new version based on the same old state. The thread that writes later can overwrite the update from the thread that wrote earlier.

Diagram:

```text
Ban đầu: state S0

Thread A: get S0 -------- tạo S1 -------- set S1
Thread B:      get S0 -------- tạo S2 -------- set S2

Kết quả cuối: S2
Cập nhật tạo ra S1 có thể bị mất.
```

Use CAS to publish the new version only if the state is still the version that was read:

```java
for (;;) {
    Config current = configRef.get();
    Config updated = current.withFeature("audit", true);

    if (configRef.compareAndSet(current, updated)) {
        break;
    }
    // Thread khác đã thay state; đọc lại và tính lại.
}
```

If CAS fails, the thread must not keep using the result based on the old state. It reads the new state and recomputes.

## 5. CAS loop and immutable state updates

A general update pattern:

```java
public Config enableFeature(String feature) {
    for (;;) {
        Config current = configRef.get();
        Config updated = current.withFeature(feature, true);

        if (configRef.compareAndSet(current, updated)) {
            return updated;
        }
    }
}
```

A CAS loop has three steps:

1. Read the current reference.
2. Create the next state based on the value just read.
3. Attempt to replace the reference if it still points to the exact object that was read.

If another thread wins first, CAS returns `false`; the loop retries with the new state. This approach avoids overwriting updates already published by another thread.

This pattern fits **immutable state** especially well: instead of mutating the current object, create a new object containing the entire desired state and swap a single reference.

Do not place operations with non-repeatable side effects inside the computation of `updated`: CAS can fail and cause the loop to run multiple times.

## 6. Complete example: publishing immutable configuration

```java
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

final class Config {
    private final long version;
    private final Set<String> enabledFeatures;

    Config(long version, Set<String> enabledFeatures) {
        this.version = version;
        this.enabledFeatures = Collections.unmodifiableSet(
                new HashSet<String>(enabledFeatures));
    }

    long getVersion() {
        return version;
    }

    boolean isEnabled(String feature) {
        return enabledFeatures.contains(feature);
    }

    Config withFeature(String feature, boolean enabled) {
        Set<String> copy = new HashSet<String>(enabledFeatures);

        if (enabled) {
            copy.add(feature);
        } else {
            copy.remove(feature);
        }

        return new Config(version + 1, copy);
    }
}

public final class ConfigStore {
    private final AtomicReference<Config> current =
            new AtomicReference<Config>(
                    new Config(0, Collections.<String>emptySet()));

    public Config get() {
        return current.get();
    }

    public Config setFeature(String feature, boolean enabled) {
        for (;;) {
            Config oldConfig = current.get();
            Config newConfig = oldConfig.withFeature(feature, enabled);

            if (current.compareAndSet(oldConfig, newConfig)) {
                return newConfig;
            }
        }
    }
}
```

Each `Config` version does not change after creation. Writers create a new version and CAS the reference; readers only need to call `current.get()` once and use that version without locking to prevent the object from being modified mid-use.

In the example, the feature set is copied and wrapped with `Collections.unmodifiableSet`; this prevents external modification of the set structure after the configuration is published. If elements inside the set are mutable objects, the state of those objects themselves must still be protected.

## 7. getAndSet: replacing a reference and retrieving the old value

`getAndSet(newValue)` performs an atomic read-modify-write operation: it replaces the current value and returns the old reference.

```java
AtomicReference<Connection> connectionRef =
        new AtomicReference<Connection>(initialConnection);

Connection previous =
        connectionRef.getAndSet(replacementConnection);

closeIfOwned(previous);
```

Some usage scenarios:

- Replacing a handler or strategy.
- Swapping a configuration snapshot.
- Taking ownership of an old reference for cleanup.
- Setting state to a new value in one atomic step.

Care is required with object lifecycle. After `getAndSet` publishes the new reference, other threads may begin using the new object. Closing the old object is safe only if the ownership protocol guarantees no thread is still using that object; AtomicReference does not automatically manage reference counting or resource lifecycles.

## 8. updateAndGet and getAndUpdate

Java 8 added update functions based on a `UnaryOperator<V>`:

```java
AtomicReference<Integer> count =
        new AtomicReference<Integer>(0);

Integer newValue = count.updateAndGet(value -> value + 1);
Integer oldValue = count.getAndUpdate(value -> value + 1);
```

- `updateAndGet(f)` returns the new value after the update.
- `getAndUpdate(f)` returns the value before the update.

They can be used with state objects:

```java
Config updated = configRef.updateAndGet(
        current -> current.withFeature("metrics", true));
```

These methods are more convenient than writing a CAS loop manually, but there is an important rule: the update function may be called again if contention causes CAS to fail. Therefore, the function should be pure or at least have no non-repeatable side effects.

Do not send emails, write to a database, increment an external counter, or create a one-time resource inside the update lambda if retries could execute the side effect multiple times. Compute the new state in the lambda; perform side effects after knowing the update succeeded, with an appropriate idempotency protocol.

## 9. accumulateAndGet: combining state with an input

`accumulateAndGet(x, accumulator)` combines the current value with an input value and publishes the result:

```java
AtomicReference<String> latest =
        new AtomicReference<String>("");

String combined = latest.accumulateAndGet(
        "event-A",
        (current, incoming) ->
                current.isEmpty() ? incoming : current + "," + incoming);
```

`getAndAccumulate` is similar but returns the old value.

With complex data types, the accumulator may still be re-evaluated under contention. Do not put side effects inside the accumulator. If the combining operation is not commutative or input order matters, clearly note that the result depends on the order in which CAS succeeds, not the order in which threads start calling the method.

## 10. CAS compares identity, not equals

This is a rule to remember when working with objects:

```java
final class Token {
    final String value;

    Token(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof Token)) {
            return false;
        }
        return value.equals(((Token) other).value);
    }
}

Token first = new Token("A");
Token second = new Token("A");

AtomicReference<Token> ref =
        new AtomicReference<Token>(first);

System.out.println(first.equals(second)); // true
System.out.println(ref.compareAndSet(second, new Token("B"))); // false
```

CAS uses identity because it needs to confirm the reference has not been replaced since the thread read it. If `equals` were used, a different object with equivalent content could cause a thread to update based on a version it never actually observed.

If business state has value-based equality, represent versions with immutable objects and use CAS on the specific reference that was read.

## 11. AtomicReference does not automatically make the inner object thread-safe

AtomicReference protects the operation of changing **the reference stored in the atomic cell**. It does not automatically synchronize all fields of the referenced object.

Unsafe example:

```java
final class MutableState {
    int counter;
}

AtomicReference<MutableState> ref =
        new AtomicReference<MutableState>(new MutableState());

ref.get().counter++; // Không nguyên tử chỉ vì ref là AtomicReference.
```

Two threads can read the same object and then increment `counter`; the increment consists of separate read, add, and write operations and can lose updates.

Design approaches:

- Use immutable objects and swap the entire reference using CAS.
- Use `AtomicInteger` or an appropriate atomic field for the field that needs updating.
- Use a lock/`synchronized` if the invariant involves multiple fields or multiple operations.
- Use specialized concurrent data structures if the problem involves a map, queue, or set.

AtomicReference is suitable when the unit of consistency is a reference to a state version, not when automatic locking of an object graph is needed.

## 12. Memory visibility and the Java Memory Model

Atomic operations provide memory effects defined in the API and concurrency package. In particular, `get()`/`set()` of AtomicReference have semantics corresponding to volatile accesses; CAS operations have strong memory effects to publish atomic updates.

Example:

```java
final class Settings {
    final String endpoint;
    final int timeoutMillis;

    Settings(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Settings> settingsRef =
        new AtomicReference<Settings>();

// Thread cấu hình
Settings settings = new Settings("https://service", 1500);
settingsRef.set(settings);

// Thread sử dụng
Settings observed = settingsRef.get();
if (observed != null) {
    call(observed.endpoint, observed.timeoutMillis);
}
```

When an object finishes initialization and is then published through an atomic operation, a thread reading the reference via the atomic can observe the published state according to the memory consistency guarantee. `final` fields also make immutable objects easier to reason about.

However, if after publication a thread continues modifying a mutable field without synchronization, the atomic operation on the reference does not automatically make those field modifications safe. A separate synchronization protocol is needed for any mutations after publication.

## 13. The ABA problem

CAS checks whether the current reference is still equal to the reference that was read. This leads to a problem called **ABA**:

1. Thread A reads reference A.
2. Thread B changes A to B.
3. Thread B changes B back to the exact reference A.
4. Thread A performs CAS with expected A; CAS succeeds because the current reference is A again.

Thread A does not notice that the state passed through B. If the logic only cares about the current reference value, this may be acceptable. However, if every change or a sequence of intermediate state transitions matters, ABA can allow CAS to succeed based on an outdated assumption.

Diagram:

```text
Thread A: read A ---------------------- CAS(A -> C)
                         |
Thread B:                A -> B -> A
                         |
Kết quả: CAS của A có thể thành công,
dù state đã thay đổi rồi quay về A.
```

ABA is often mentioned in lock-free stack/queue algorithms and state machines using CAS. Not every AtomicReference application needs to handle ABA; it is only needed when correctness depends on the reference never having changed between two observations.

## 14. AtomicStampedReference: pairing a reference with a version stamp

`AtomicStampedReference<V>` stores a pair consisting of a reference and an integer stamp. CAS succeeds only if both the reference and the stamp match.

```java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> ref =
        new AtomicStampedReference<String>(initial, 0);

int[] stampHolder = new int[1];
String observed = ref.get(stampHolder);
int observedStamp = stampHolder[0];

boolean changed = ref.compareAndSet(
        observed,
        "B",
        observedStamp,
        observedStamp + 1);
```

If the reference goes A → B → A while the stamp increments on each transition, a thread holding the old stamp will not succeed with CAS even though the reference returns to A.

The stamp is a 32-bit integer; if the system increments the stamp enough times to wrap around, it is still possible for the same reference/stamp pair to reappear. For most applications, wrap-around is impractical within the lifetime of a single operation, but the design must be aware of this limit.

## 15. AtomicMarkableReference: attaching a flag to a reference

`AtomicMarkableReference<V>` stores a pair consisting of a reference and a boolean mark. It is useful when state needs a simple marker flag, such as whether a node has been marked for deletion.

```java
import java.util.concurrent.atomic.AtomicMarkableReference;

Node initialNode = new Node();
AtomicMarkableReference<Node> ref =
        new AtomicMarkableReference<Node>(initialNode, false);

boolean[] markHolder = new boolean[1];
Node observed = ref.get(markHolder);

boolean marked = ref.compareAndSet(
        observed,
        observed,
        false,
        true);
```

Unlike a stamp that can carry a version, a mark has only two states. It helps distinguish references with the same identity but different mark states. If detecting multiple consecutive changes is needed, a stamp is usually more suitable.

## 16. compareAndSet with null and one-time installation

AtomicReference can hold `null`. A common pattern is allowing only one thread to install the first value:

```java
AtomicReference<Service> serviceRef =
        new AtomicReference<Service>();

Service candidate = createService();

if (!serviceRef.compareAndSet(null, candidate)) {
    candidate.close();
}

Service service = serviceRef.get();
```

CAS ensures only one thread can replace `null` with the first candidate. Losing threads must handle the candidate they created but did not publish, such as releasing resources.

If creating the candidate is expensive or has side effects, consider another lazy initialization mechanism. AtomicReference only solves publishing a single winning reference; it does not automatically clean up losing candidates.

## 17. AtomicReference compared with volatile, synchronized, and ConcurrentHashMap

| Mechanism | Main guarantee | When to use |
|---|---|---|
| `volatile T` | Visibility and access ordering for a reference variable; single read/write | Only publishing/replacing a reference is needed, without conditional CAS |
| `AtomicReference<T>` | Atomic get/set, CAS, and updates on a reference | Conditional updates or atomic read-modify-write are needed |
| `synchronized` / Lock | Protects critical section, can maintain invariants across multiple variables/operations | Coordinating multiple fields or multiple steps is needed |
| `ConcurrentHashMap` | Concurrent and per-key atomic map operations via appropriate APIs | Key-value data accessed concurrently |

You should not replace every lock with AtomicReference. A CAS loop may retry many times under high contention; a lock can be simpler if multiple variables must be updated as one consistent unit.

Similarly, `volatile` does not replace CAS for the "update only if the value is still the value I read" pattern. `volatile` guarantees visibility, but a read-check-write sequence is still not an atomic operation.

## 18. One AtomicReference does not create a transaction across multiple references

If a business operation must update two AtomicReference instances at once, each CAS is atomic only on its own cell. Another thread can observe the new state of the first cell and the old state of the second cell.

Example:

```java
AtomicReference<Account> fromRef = new AtomicReference<Account>();
AtomicReference<Account> toRef = new AtomicReference<Account>();

// Cập nhật hai ô riêng rẽ không phải một transaction chung.
fromRef.set(updatedFrom);
toRef.set(updatedTo);
```

If publishing a state composed of multiple components simultaneously is needed, group them into an immutable object:

```java
final class TransferState {
    final Account from;
    final Account to;

    TransferState(Account from, Account to) {
        this.from = from;
        this.to = to;
    }
}

AtomicReference<TransferState> stateRef =
        new AtomicReference<TransferState>(initialState);
```

Then CAS a single reference to the entire snapshot. If an invariant spans external databases, resources, or multiple systems, an in-memory AtomicReference does not replace distributed transactions or database transactions.

## 19. Performance and contention

CAS does not mean every update succeeds on the first try. When multiple threads update one AtomicReference concurrently:

- Multiple threads may read the same version.
- Only one thread succeeds with CAS for that expected reference.
- Losing threads must read again and recompute.
- Retry cost increases when contention is high.

Some guidelines:

- Keep the function computing the new state short and free of side effects.
- Do not perform I/O inside a CAS loop.
- Measure contention and retry counts before optimizing.
- If state consists of multiple variables, consider a lock to simplify invariants.
- If an integer counter under high contention is needed, consider `LongAdder` instead of having all threads contend on an AtomicReference holding a number.

AtomicReference provides atomicity per the API contract; one should not infer that algorithms using it are always wait-free or always faster than `synchronized`. Performance depends on workload, JVM, hardware, and contention level.

## 20. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking CAS uses `equals` | CAS fails with objects of different identity even if `equals` is true | Compare using the exact reference that was read |
| Reading then calling `set` when read-modify-write is needed | Lost updates between threads | Use a CAS loop or `updateAndGet` |
| Mutating the inner object and thinking AtomicReference protects fields | Data race on mutable state | Use immutable objects, atomic fields, or locks |
| Having side effects in an update lambda | Side effect can run multiple times on retry | Keep function pure, perform side effects after commit |
| Ignoring CAS failure | Results based on stale state are dropped or written incorrectly | Read again and recompute |
| Ignoring ABA | CAS may succeed after A → B → A | Use AtomicStampedReference when versions are needed |
| Using multiple AtomicReference instances for one invariant | Other threads see half-old, half-new state | Group state into an immutable holder |
| Creating a candidate holding resources and not cleaning up on CAS failure | Resource leak | Clean up losing candidates |
| Using a CAS loop for very high contention without measuring | Retries and CPU usage increase | Benchmark, consider Lock or another structure |
| Using AtomicReference instead of ConcurrentHashMap | Must manage all map updates manually | Choose a concurrent collection matching the data structure |

## 21. Practice exercises

**Context:** A service publishes runtime configuration. Multiple threads may request enabling/disabling features; readers need to obtain a consistent configuration version without locking while using it.

### Exercise A — Basic CAS setup

1. Create an `AtomicReference<Config>` with an initial configuration.
2. Read the reference using `get()`.
3. Use `compareAndSet` to replace it with a new version.
4. Have two threads concurrently update from the same version and observe that one CAS can fail.
5. Write a CAS loop to retry based on the new state.

### Exercise B — Testing identity vs. equals

1. Create two different objects where `equals()` returns `true`.
2. Put the first object into AtomicReference.
3. Use the second object as `expected` in CAS.
4. Explain why CAS fails.
5. Replace `expected` with the exact reference that was read and check the result.

### Exercise C — Update function with retries

1. Use `updateAndGet` to change the configuration.
2. Increase contention with multiple writers.
3. Count how many times the lambda is called and how many updates succeed.
4. Put an experimental side effect in the lambda to observe that it can repeat.
5. Move the side effect after the update succeeds.

### Exercise D — Demonstrating ABA

1. Thread A reads reference A.
2. Thread B changes A → B → A.
3. Thread A performs CAS expecting A.
4. Observe that CAS can succeed.
5. Repeat using AtomicStampedReference and increment the stamp on each transition.

### Exercise E — Immutable snapshot

1. Create a `Config` class with `final` fields.
2. Each update creates a new `Config` object instead of modifying the old object.
3. Publish the new version using CAS.
4. Have multiple readers call `get` once and then use the snapshot.
5. Demonstrate that a reader never sees half-old/half-new configuration.

**Completion criteria:** correctly explain identity-based CAS, write a CAS loop, understand that update lambdas can retry, distinguish an atomic reference from a thread-safe object, and know when to handle ABA or group state into an immutable holder.

## 22. Key takeaways

- `AtomicReference<V>` manages a single reference and provides atomic read/write/update operations.
- `compareAndSet(expected, update)` compares reference identity (`==`), without using `equals()`.
- A CAS loop reads the state, computes a new state, and publishes only if the reference is still the version that was read.
- `getAndSet` atomically replaces the reference and returns the old value.
- `updateAndGet`, `getAndUpdate`, and `accumulateAndGet` are convenient, but the update function can be called again under contention; do not put non-repeatable side effects inside them.
- AtomicReference provides memory visibility for the reference and state publication; it does not automatically make an inner mutable object thread-safe.
- Immutable state allows readers to obtain a snapshot via a single `get` and avoid observing an object modified mid-use.
- ABA occurs when a reference goes A → B → A; use AtomicStampedReference or AtomicMarkableReference if additional metadata for CAS is needed.
- Multiple separate AtomicReference instances do not form a shared transaction; group invariants into an immutable holder if simultaneous publication is needed.
- Volatile suffices for simple reference reads/writes; AtomicReference is needed for conditional updates; Lock fits multi-operation invariants.
- CAS may retry under contention; do not assume it is always faster than locks or always wait-free.

### Standard references

- [Java SE API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [Java SE API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html)
- [Java SE API — AtomicMarkableReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicMarkableReference.html)
- [Java SE API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [Java SE API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java SE API — java.util.concurrent.atomic package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
