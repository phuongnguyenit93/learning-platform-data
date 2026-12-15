# Time Limits and Side Effects in ConcurrentHashMap Compute Functions

## 1. Why can a "small" lambda slow down the entire system?

`ConcurrentHashMap<K,V>` is designed for concurrent access by multiple threads. Alongside `get`, `put`, and `putIfAbsent`, Java provides key-based computation methods such as `computeIfAbsent`, `computeIfPresent`, `compute`, and `merge`. These are powerful tools for updating a key **atomically**, but they come with a critical constraint: **the mapping/remapping function must be short, simple, and must not update the map being computed**.

A seemingly natural yet dangerous example:

```java
// Anti-pattern; DO NOT use for slow I/O.
cache.computeIfAbsent(userId, id -> {
    return remoteService.fetchUser(id); // May wait on network for a long time.
});
```

`computeIfAbsent` is an atomic operation on the map, so while the callback is running, some update operations from other threads **may be blocked**. If the callback takes seconds due to I/O, waiting on another lock, sleeping, or awaiting a future, the latency of other operations can spike sharply. `ConcurrentHashMap` **has no automatic timeout parameter for callbacks**.

Another anti-pattern:

```java
// Anti-pattern; DO NOT update the same map inside the callback.
map.computeIfAbsent("A", key -> {
    map.put("B", "other");  // Violates contract.
    return "value";
});
```

A callback can mutate things outside the map, but those side effects **are not protected by `ConcurrentHashMap`'s transaction**. If the callback is invoked again in another invocation, returns `null`, or throws an exception, external side effects **are not automatically rolled back**.

This lesson focuses specifically on: **execution time limits and side effects in `ConcurrentHashMap` compute functions**. Topics include the API contract, causes of contention, deadlock/recursive updates, exceptions, `null`, the true meaning of "exactly once", pure callback design, moving I/O outside the critical section, the `LongAdder` and `CompletableFuture` patterns, concurrency testing, and a production checklist.

These APIs have existed since Java 8 and **still apply in modern Java**. The examples are written in JDK 17+-compatible Java and use no legacy techniques. Differences between `Map`, `ConcurrentMap`, and `ConcurrentHashMap` itself are clearly noted because these types **do not share identical execution guarantees**.

## 2. The four compute methods and when callbacks run

| Method | When does the callback run? | Callback input | If callback returns `null` |
| --- | --- | --- | --- |
| `computeIfAbsent(k, f)` | Only when the key has no mapping | `f(k)` | Adds no mapping |
| `computeIfPresent(k, f)` | Only when the key currently has a mapping | `f(k, oldValue)` | Removes existing mapping |
| `compute(k, f)` | Every invocation of the method | `f(k, oldValueOrNull)` | Removes mapping if present; if absent, stays absent |
| `merge(k, nonNullValue, f)` | Only when the key already has a mapping | `f(oldValue, suppliedValue)` | Removes existing mapping |

With `merge`, if the key has no mapping yet, it inserts `nonNullValue` directly and **does not call the remapping function**. Do not confuse this with `compute` or `computeIfAbsent`.

### 2.1. API signatures

```java
// Illustrative signatures, not a standalone program.
V computeIfAbsent(
    K key,
    Function<? super K, ? extends V> mappingFunction
);

V computeIfPresent(
    K key,
    BiFunction<? super K, ? super V, ? extends V> remappingFunction
);

V compute(
    K key,
    BiFunction<? super K, ? super V, ? extends V> remappingFunction
);

V merge(
    K key,
    V value,
    BiFunction<? super V, ? super V, ? extends V> remappingFunction
);
```

In `ConcurrentHashMap`, **`null` keys and values are not supported**. Thus `get(k)==null` indicates the absence of a mapping. A callback returning `null` means **do not store / remove**, not "store a null value."

### 2.2. How far does atomicity reach?

`compute` and its variants on `ConcurrentHashMap` execute an update on **a single key** atomically with respect to related competing updates. There is no automatic transaction spanning:

- Updates across multiple different keys.
- External databases or HTTP services.
- Writing logs, sending emails, or emitting events.
- Reading/writing mutable objects held outside the map.
- Separate method calls over time.

Therefore, a callback can **compute and publish a new value** atomically in the map, but **cannot make all of the callback's side effects atomic**.

## 3. What the API contract actually requires

The current `ConcurrentHashMap` Javadoc states clearly for `computeIfAbsent`, `computeIfPresent`, and `compute`:

- The method completes atomically.
- The callback is invoked exactly once **per eligible invocation**: `computeIfAbsent` only when absent, `computeIfPresent` only when present, `compute` on every invocation.
- Some attempted updates by other threads **may be blocked while the callback runs**.
- The callback should be **short and simple**.
- The callback **must not update this map itself during computation**.
- Recursively updating the map may cause `IllegalStateException` **if the implementation detects** a situation that would not terminate.

`merge` is also atomic and requires a short remapping function that does not update other mappings of the same map.

**Important:** The promise "exactly once per invocation" does **not** mean "at most once in the application's lifetime" or "the callback's side effects are processed exactly-once across all systems."

If no value is created (callback returns `null` or throws an exception), the mapping is later removed, or multiple independent invocations occur, the callback may be called multiple times **across those invocations**. If you attach a non-idempotent action to a callback, you cannot rely on map atomicity to ensure that action happens only once system-wide.

### 3.1. Why distinguish `Map`/`ConcurrentMap` from `ConcurrentHashMap`?

`Map` has default methods for `compute`, `computeIfAbsent`, and `merge`, but provides no atomicity guarantee for arbitrary implementations. Some `ConcurrentMap` default methods may use a `replace`/`remove` retry loop under contention, so the callback may be evaluated multiple times. `ConcurrentHashMap` provides its own implementation with the specific contract above.

When writing a library accepting a `Map<K,V>` or `ConcurrentMap<K,V>` parameter, **do not assume every implementation promises once-per-invocation callbacks**. Read the Javadoc of the **actual map type**.

## 4. Example 1 — which callback runs, when does it write/delete?

Create the file **ComputeMethodsDemo.java**:

```java
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ComputeMethodsDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();

        AtomicInteger calls = new AtomicInteger();

        System.out.println("first=" +
            map.computeIfAbsent("a", k -> {
                calls.incrementAndGet(); // Count to observe in demo.
                return "A";
            }));

        System.out.println("second=" +
            map.computeIfAbsent("a", k -> {
                calls.incrementAndGet();
                return "B";
            }));

        System.out.println("calls=" + calls.get());

        System.out.println("present=" +
            map.computeIfPresent(
                "a", (k, v) -> v + "!"
            ));

        System.out.println("missingPresent=" +
            map.computeIfPresent(
                "z", (k, v) -> "X"
            ));

        System.out.println("computed=" +
            map.compute(
                "b", (k, v) -> v == null ? "B" : v + "+"
            ));

        System.out.println("merged=" +
            map.merge(
                "a", "?",
                (oldValue, newValue) ->
                    oldValue + newValue
            ));

        System.out.println("mergeAbsent=" +
            map.merge(
                "c", "C",
                (oldValue, newValue) -> "UNUSED"
            ));

        System.out.println("removed=" +
            map.compute("b", (k, v) -> null));

        System.out.println("snapshot=" +
            new TreeMap<>(map));
    }
}
```

```bash
javac ComputeMethodsDemo.java
java ComputeMethodsDemo
```

Verified stdout:

```text
first=A
second=A
calls=1
present=A!
missingPresent=null
computed=B
merged=A!?
mergeAbsent=C
removed=null
snapshot={a=A!?, c=C}
```

**Analysis:**

1. In the second invocation of `computeIfAbsent("a", ...)`, the key already has a value so the second callback **does not run**.
2. `computeIfPresent` only runs its callback when the key currently exists.
3. `compute("b", ...)` receives `null` as `oldValue` when the key is initially absent.
4. `merge("a","?",...)` calls the callback because `a` already exists.
5. `merge("c","C",...)` adds `C` directly, **without calling the callback**.
6. `compute("b", ..., -> null)` removes the mapping for `b`.

`AtomicInteger calls` in the example is solely a counter to observe how many times the callback is invoked; in production, callbacks with side effects should be weighed carefully. When designing business logic, prefer computing only the **return value** inside the callback.

## 5. Why do long callbacks cause contention?

`ConcurrentHashMap` uses internal synchronization mechanisms so an operation updating a key does not suffer inconsistent contention. When a callback of `computeIfAbsent`/`compute`/`merge` is running, the operation may need to hold an appropriate synchronization state or reservation during that time.

A typical timeline:

```text
Thread A                         Thread B
   |                                |
computeIfAbsent("hot", f)             |
   |                                |
   +--- starts f()                  |
   |    (waits 2s on I/O)           |
   |                           computeIfAbsent("hot", g)
   |                                |
   |                                +--- waits for A
   |                                |
   +--- f() returns value           |
   +--- publishes mapping           |
                                    +--- reads existing value
                                    +--- g() does not need to run
```

**Do not misunderstand:** This does not mean **the entire map is locked**. Updates on other keys can proceed in parallel; however, some update operations may contend internally, such as on the same key or related structural regions/buckets. The Javadoc intentionally does not promise a fixed blocking duration or a specific locking scheme.

### 5.1. Operations to avoid inside a callback

- HTTP requests, RPCs, database queries with unpredictable latency.
- `Thread.sleep`, `wait`, `Future.get`, `CompletableFuture.join`.
- `CountDownLatch.await` waiting for a signal from another thread.
- Waiting on a mutex held by other code.
- Synchronous file or network access.
- Running very heavy CPU algorithms or unbounded loops.
- Parsing untrusted data with uncontrolled cost.
- Synchronous logging that may block on an I/O device.
- Calling `compute`/`put` again on **the same map**.

**Design rule:** A callback should only perform **in-memory operations with small, reasonably bounded execution time under realistic load**, without uncontrolled external waiting.

### 5.2. There is no "compute timeout"

`computeIfAbsent` and `compute` **have no deadline/timeout parameter**. If a thread calls `future.get(100, TimeUnit.MILLISECONDS)` to wait for a task running `map.compute(...)`, that timeout **only limits how long the thread waits on the future**.

The original task can **continue running**, potentially still holding synchronization state of the map. `Future.cancel(true)` only sends an interrupt request where supported; it **does not guarantee the callback stops** or that side effects roll back. Therefore, "wrapping `compute` in an executor + `get(timeout)`" **does not by itself solve** the risk of long-running callbacks.

## 6. Example 2 — demonstrating waiting when the same key is being computed

Create the file **BlockingDemo.java**:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public class BlockingDemo {
    public static void main(String[] args)
            throws Exception {
        ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();

        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch attempted = new CountDownLatch(1);
        AtomicInteger created = new AtomicInteger();

        try {
            Future<String> first = pool.submit(() ->
                map.computeIfAbsent("hot", k -> {
                    created.incrementAndGet();
                    entered.countDown();

                    // Intentionally block to demonstrate:
                    // DO NOT do this in production.
                    try {
                        if (!release.await(
                                4, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "timed out"
                            );
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(ex);
                    }

                    return "ready";
                })
            );

            if (!entered.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not entered"
                );
            }

            Future<String> second = pool.submit(() -> {
                attempted.countDown();
                return map.computeIfAbsent(
                    "hot", k -> {
                        created.incrementAndGet();
                        return "second";
                    }
                );
            });

            if (!attempted.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not attempted"
                );
            }

            try {
                second.get(100, TimeUnit.MILLISECONDS);
                System.out.println(
                    "secondBeforeRelease=DONE"
                );
            } catch (TimeoutException ex) {
                System.out.println(
                    "secondBeforeRelease=WAITING"
                );
            } finally {
                release.countDown();
            }

            System.out.println("first=" +
                first.get(3, TimeUnit.SECONDS));

            System.out.println("second=" +
                second.get(3, TimeUnit.SECONDS));

            System.out.println("created=" +
                created.get());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

```bash
javac BlockingDemo.java
java BlockingDemo
```

Verified stdout with latches enforcing ordering:

```text
secondBeforeRelease=WAITING
first=ready
second=ready
created=1
```

**Essence of the demo:** Thread A holds the callback on key `"hot"` while awaiting the latch; thread B also wants to create the mapping for the same key and thus cannot complete before A is released. Afterward, both threads receive the same value `"ready"`; the second callback does not need to run.

**This is an intentional anti-pattern experiment.** Do not use `CountDownLatch.await` in production callbacks. The `get(...)` timeouts only protect the test from hanging indefinitely and **do not define a timeout for `ConcurrentHashMap`**.

## 7. Atomic increment: short, correct, and fast work

A valid use case for `compute` is updating a counter with an in-memory calculation:

```java
// Illustrative snippet.
map.compute("hits",
    (key, oldValue) ->
        oldValue == null ? 1 : oldValue + 1
);
```

The callback needs no I/O, makes no other updates to the map, and shares no external mutable object. Each invocation inspects the key's value per `ConcurrentHashMap`'s contract and publishes the new result atomically.

**Do not replace with `get` + `put`:**

```java
// Anti-pattern: lost updates occur when multiple threads run concurrently.
Integer old = map.get("hits");
map.put("hits", old == null ? 1 : old + 1);
```

Two threads can read the same old value and both write the same new value, losing an increment.

### Example 3 — AtomicCounterDemo.java

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class AtomicCounterDemo {
    public static void main(String[] args)
            throws Exception {
        ConcurrentHashMap<String, Integer> map =
            new ConcurrentHashMap<>();

        ExecutorService pool =
            Executors.newFixedThreadPool(4);

        try {
            List<Future<?>> jobs = new ArrayList<>();

            for (int i = 0; i < 4; i++) {
                jobs.add(pool.submit(() -> {
                    for (int j = 0; j < 1000; j++) {
                        map.compute(
                            "hits",
                            (k, v) -> v == null ? 1 : v + 1
                        );
                    }
                }));
            }

            for (Future<?> job : jobs) {
                job.get(5, TimeUnit.SECONDS);
            }

            System.out.println("hits=" +
                map.get("hits"));

            System.out.println("keys=" +
                map.size());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

```bash
javac AtomicCounterDemo.java
java AtomicCounterDemo
```

Stdout:

```text
hits=4000
keys=1
```

There are 4 threads × 1000 increments; after awaiting all tasks, the counter equals 4000. This is **a short update on a single key**, far more appropriate than slow I/O inside a callback.

**Limitation:** `Integer` can overflow if the counter exceeds `Integer.MAX_VALUE`; for large counters, choose an appropriate type/value/strategy such as `LongAdder`. The result of `map.size()` or reading an aggregate state while multiple updates are occurring does not mean the map provides a global transactional snapshot.

## 8. Side effects: why is "exactly once" easily misunderstood?

A **side effect** is behavior beyond simply producing a return value, for example:

- Writing to a database, sending an email, creating an invoice.
- Emitting a Kafka event, writing to a queue, calling an HTTP API.
- Incrementing a shared counter outside the map.
- Mutating a mutable `List` or an external object's field.
- Writing logs, modifying files, updating another map.

Even when `ConcurrentHashMap` calls the callback exactly once for an eligible invocation, **the callback can still run again in another invocation** if no mapping was created, the mapping was removed, or the application retries after failure.

### 8.1. Side effects are not rolled back

```text
1) Callback executes externalSideEffect()
2) Callback encounters an exception
3) Map keeps the old value or creates no mapping
4) Caller retries
5) externalSideEffect() runs again
```

The map mutation is atomic for one key; external side effects **are not inside that transaction**.

### 8.2. If the callback returns null

`computeIfAbsent` returns `null` and stores no mapping. A subsequent invocation for the same key still sees it as absent and can call the callback again. If the callback sends an email and then returns null, repeated calls can send **multiple emails** while the map stays empty.

### 8.3. If the callback throws an exception

`computeIfAbsent` creates no mapping when the callback throws `RuntimeException`/`Error`. `compute`, `computeIfPresent`, and `merge` preserve the existing mapping when the remapping function throws an exception. That does not undo side effects that already occurred **outside the map** before the error.

### Example 4 — RetrySideEffectDemo.java

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class RetrySideEffectDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();

        AtomicInteger attempts =
            new AtomicInteger();

        for (int i = 0; i < 2; i++) {
            map.computeIfAbsent("missing", key -> {
                attempts.incrementAndGet();
                return null;
            });
        }

        System.out.println("attempts=" +
            attempts.get());

        System.out.println("contains=" +
            map.containsKey("missing"));

        AtomicInteger notifications =
            new AtomicInteger();

        for (int i = 0; i < 2; i++) {
            try {
                map.computeIfAbsent("bad", key -> {
                    notifications.incrementAndGet();
                    throw new IllegalArgumentException(
                        "bad"
                    );
                });
            } catch (IllegalArgumentException ex) {
                System.out.println("error=" +
                    ex.getMessage());
            }
        }

        System.out.println("notifications=" +
            notifications.get());

        System.out.println("badPresent=" +
            map.containsKey("bad"));
    }
}
```

```bash
javac RetrySideEffectDemo.java
java RetrySideEffectDemo
```

Stdout:

```text
attempts=2
contains=false
error=bad
error=bad
notifications=2
badPresent=false
```

The `AtomicInteger` instances in the example simulate side effects so the counts are easy to see. After two invocations, the side effect occurred twice, yet **no mapping was stored**.

In a real application, replacing `notifications.incrementAndGet()` with sending a notification or charging money can have severe consequences. **Do not place non-idempotent business actions inside a remapping function**, and do not treat the map as a distributed transaction system.

## 9. Recursion and updating the same map: violating the contract

Callbacks of `computeIfAbsent`/`compute`/`computeIfPresent` must not update the `ConcurrentHashMap` being called. Dangerous cases:

```java
// Anti-pattern: recursive update on the same key.
map.computeIfAbsent("A", key ->
    map.computeIfAbsent("A", another -> "value")
);
```

```java
// Anti-pattern: even updating a different key violates the contract.
map.compute("A", (key, oldValue) -> {
    map.put("B", "changed");
    return "new";
});
```

```java
// Anti-pattern: calling map.merge inside the mapping function.
map.computeIfAbsent("A", key -> {
    map.merge("B", 1, Integer::sum);
    return 100;
});
```

**It is not enough to avoid only the current key.** The contract requires **not modifying that map from inside the callback**; updates to other keys are not considered safe either.

`IllegalStateException` may be thrown when `ConcurrentHashMap` **detects** a recursive update that would not terminate. However, this detection mechanism is **best-effort**: never write broken code expecting the exception to always be thrown.

### 9.1. Map access outside callbacks also needs clear design

If you want to update `"A"` and `"B"` together, no `compute("A",...)` call automatically creates a two-key transaction. Identify the requirement:

- If you only need each key atomic: call two **separate** operations, accepting intermediate states.
- If you must preserve an invariant across two keys: design a single immutable state under one key, or use synchronization/transactions at the appropriate layer.
- If external side effects are needed: perform them **after the callback finishes** with proper idempotency/retry mechanisms.

### Example 5 — RecursiveUpdateDemo.java

```java
import java.util.concurrent.ConcurrentHashMap;

public class RecursiveUpdateDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
            new ConcurrentHashMap<>();

        try {
            map.computeIfAbsent(
                "a",
                key -> map.computeIfAbsent(
                    "a", other -> 42
                )
            );

            System.out.println(
                "recursive=ACCEPTED"
            );
        } catch (IllegalStateException ex) {
            System.out.println(
                "recursive=REJECTED"
            );
        }

        System.out.println("contains=" +
            map.containsKey("a"));
    }
}
```

```bash
javac RecursiveUpdateDemo.java
java RecursiveUpdateDemo
```

Stdout in the tested JDK:

```text
recursive=REJECTED
contains=false
```

**Warning:** This example **intentionally violates the contract** to demonstrate the error. Do not rely on this exception message or exception class for normal control flow in production. In particular, recursion across different keys or multi-key dependencies can create unpredictable situations that detection does not always catch.

## 10. Exceptions, null, and mapping consistency

Remember the following table:

| Method | When callback throws exception | When callback returns null |
| --- | --- | --- |
| `computeIfAbsent` | No new mapping added | No new mapping added |
| `computeIfPresent` | Old mapping unchanged | Removes existing mapping |
| `compute` | Old mapping unchanged | Removes mapping if previously present |
| `merge` | Old mapping unchanged | Removes existing mapping if callback was called |

In every case, **external side effects before the exception are not rolled back**.

`ConcurrentHashMap` forbids `null` as a key or value. `merge(k, null, f)` throws `NullPointerException`; returning null from the callback when invoked means **remove mapping**, not write null. If the business logic needs to represent "processed with no result," consider a concrete value like `Optional` or an appropriate result enum/record rather than relying on `null` for cached cases.

### Example 6 — ExceptionSemanticsDemo.java

```java
import java.util.concurrent.ConcurrentHashMap;

public class ExceptionSemanticsDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
            new ConcurrentHashMap<>();

        map.put("x", 7);

        try {
            map.compute("x", (k, v) -> {
                throw new IllegalStateException(
                    "failed"
                );
            });
        } catch (IllegalStateException ex) {
            System.out.println(
                "error=" + ex.getMessage()
            );
        }

        System.out.println("x=" + map.get("x"));

        System.out.println("deleted=" +
            map.computeIfPresent(
                "x", (k, v) -> null
            ));

        System.out.println("contains=" +
            map.containsKey("x"));

        System.out.println("merging=" +
            map.merge("y", 1, Integer::sum));

        System.out.println("sum=" +
            map.merge("y", 2, Integer::sum));
    }
}
```

```bash
javac ExceptionSemanticsDemo.java
java ExceptionSemanticsDemo
```

Stdout:

```text
error=failed
x=7
deleted=null
contains=false
merging=1
sum=3
```

An error in `compute` **does not change mapping `x`**, which stays 7. Returning null from the callback in `computeIfPresent` removes key `x`. With `merge`, key `y` is absent so 1 is inserted directly; the next invocation uses the `Integer::sum` callback to yield 3.

**Do not design callbacks assuming exceptions will auto-retry.** The application itself decides retries based on policy, max attempts, error classification, and idempotency.

## 11. Pure callbacks: the safest principle

A good callback typically has these traits:

1. **Depends only on parameters** `key` and `oldValue` along with necessary constants/immutables.
2. **Does not modify the `ConcurrentHashMap` being computed**.
3. **Does not wait on I/O** or futures.
4. **Has no external side effects** requiring exactly-once semantics.
5. **Has CPU/memory cost reasonably bounded** by input size.
6. **Does not create mutable objects shared without synchronization**.
7. **Does not swallow exceptions to fabricate fake state** or silently convert errors into null.
8. **Returns a valid value**; understands the meaning of null in each method.

Good example:

```java
// Illustrative snippet: atomic and purely in-memory computation.
map.compute("quantity", (key, oldQty) -> {
    int current = oldQty == null ? 0 : oldQty;
    return Math.addExact(current, 1);
});
```

`Math.addExact` throws an exception on overflow instead of letting the number wrap around; suitable when business logic forbids negative counts caused by overflow.

### 11.1. Does "no side effects" mean absolute zero?

In practice, a callback may allocate objects, record a lightweight metric, or perform accepted logging. However, **updating the same map itself is forbidden**, and external side effects should be **avoided as much as possible** because they are prone to retries, blocking, or breaking invariants.

If you need to measure performance, take timestamps before/after the operation **outside the callback** or use a profiler/JFR. Do not place a synchronized logger, network exporter, or slow writer directly inside the remapping function.

## 12. LongAdder: effective pattern for updating per-key counters

The `ConcurrentHashMap` Javadoc introduces using `LongAdder` for a frequency map:

```java
// Illustrative snippet.
frequencyMap
    .computeIfAbsent(key, k -> new LongAdder())
    .increment();
```

Why is this reasonable?

- The callback only **creates a new `LongAdder`**, which is typically cheap and does not modify the map.
- `computeIfAbsent` ensures the map publishes only one `LongAdder` object at that key when absent.
- `increment()` happens **after `computeIfAbsent` has returned**, i.e., **outside the callback**.
- `LongAdder` supports thread-safe increments across multiple threads, often helpful for contended counters.

**However:** `LongAdder`'s `sum()` does not produce an atomic snapshot while threads are still incrementing. If an exact consistent figure at a single point in time is required, additional synchronization/quiescence or another suitable structure must be designed.

### Example 7 — LongAdderDemo.java

```java
import java.util.Arrays;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public class LongAdderDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, LongAdder> freq =
            new ConcurrentHashMap<>();

        for (String word : Arrays.asList(
            "java", "java", "map", "java", "map"
        )) {
            freq.computeIfAbsent(
                word, k -> new LongAdder()
            ).increment();
        }

        System.out.println("java=" +
            freq.get("java").sum());

        System.out.println("map=" +
            freq.get("map").sum());

        System.out.println("size=" +
            freq.size());
    }
}
```

```bash
javac LongAdderDemo.java
java LongAdderDemo
```

Stdout:

```text
java=3
map=2
size=2
```

**Important note on thread safety:** `ConcurrentHashMap` protects the mapping inside the map; it **does not automatically protect every mutable field** inside `V`. This pattern is safe because `LongAdder` itself is designed for concurrency. Do not replace `LongAdder` with a mutable `int[]` or `ArrayList`, increment/mutate it unsynchronized, and assume the map guarantees safety for that value.

## 13. Slow I/O: how to place it outside the callback?

When loading from a database or HTTP, avoid:

```java
// Anti-pattern.
UserProfile p = cache.computeIfAbsent(
    userId, id -> httpClient.fetchProfile(id)
);
```

A simple approach if **duplicate loads** under contention are acceptable:

```java
// Illustrative snippet, assuming UserProfile, userId, and client exist.
UserProfile present = cache.get(userId);
if (present != null) {
    return present;
}

// Put I/O with timeout outside the map callback:
UserProfile loaded = client.fetchWithTimeout(userId);

// Only publish the value if still absent:
UserProfile previous = cache.putIfAbsent(userId, loaded);

return previous != null ? previous : loaded;
```

**Trade-off:** Multiple threads may see the key absent and invoke I/O concurrently. That **does not corrupt the map**, though it causes duplicate load. If duplicate loads must be avoided, use a **single-flight/in-flight future** per key or a dedicated caching library with clear loading/timeout contracts.

### 13.1. Do not turn putIfAbsent into a transaction between map and external system

`putIfAbsent` is atomic when writing a single key, but **does not roll back an HTTP request** that already ran beforehand. If each HTTP request has side effects, duplicate calls remain an issue. A remote operation with side effects needs an **idempotency key**, transaction/outbox, or guarantees on the target service.

### 13.2. Avoid overwriting newer results with stale data

If while a slow load is running another thread updated the cache with fresher information, `cache.put(key, loadedOld)` can overwrite the newer data. `putIfAbsent` is only suitable when you want to insert on absence.

When a cache has a **version** or invariant state, after computing/doing I/O outside the callback, you can use `replace(key, expectedOld, newValue)` or `compute` with a callback that **only validates and publishes quickly**. You must design for stale results, ABA/versions, and retries as needed. Never treat a long `compute` as the right way to hold remote results.

## 14. Single-flight with CompletableFuture: slow work runs outside the map

One way to avoid multiple concurrent requests loading the same key is to store **a future for the in-progress work** in the map, rather than making a `computeIfAbsent` callback perform the I/O itself.

Idea:

```text
Caller A: putIfAbsent("A", futureA)
     |            |
     |          wins
     |            |
     |       schedule I/O outside map
     |
Caller B: putIfAbsent("A", futureB)
                  |
                loses
                  |
             receives futureA
                  |
        both await futureA
```

Benefit: the map update is very short. The asynchronous I/O does not run inside a `compute` callback or under the map's synchronization state.

### Example 8 — SingleFlightDemo.java

Create the file:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SingleFlightDemo {
    static CompletableFuture<String> getOrLoad(
        String key,
        ConcurrentHashMap<
            String, CompletableFuture<String>> inFlight,
        ExecutorService pool,
        CountDownLatch gate,
        AtomicInteger loads
    ) {
        CompletableFuture<String> candidate =
            new CompletableFuture<>();

        CompletableFuture<String> prior =
            inFlight.putIfAbsent(key, candidate);

        if (prior != null) {
            return prior;
        }

        // Only the winning thread schedules the slow work.
        // Do not perform I/O inside a map callback.
        try {
            pool.execute(() -> {
                try {
                    // Gate only for demo to keep the job unfinished.
                    if (!gate.await(3, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "gate"
                        );
                    }

                    loads.incrementAndGet();
                    candidate.complete("value-" + key);
                } catch (Throwable ex) {
                    candidate.completeExceptionally(ex);
                } finally {
                    // Remove only if the mapping is still this future.
                    inFlight.remove(key, candidate);
                }
            });
        } catch (RejectedExecutionException ex) {
            candidate.completeExceptionally(ex);
            inFlight.remove(key, candidate);
        }

        return candidate;
    }

    public static void main(String[] args)
            throws Exception {
        ConcurrentHashMap<
            String, CompletableFuture<String>> inFlight =
            new ConcurrentHashMap<>();

        ExecutorService pool =
            Executors.newSingleThreadExecutor();

        CountDownLatch gate =
            new CountDownLatch(1);

        AtomicInteger loads =
            new AtomicInteger();

        try {
            CompletableFuture<String> a =
                getOrLoad(
                    "A", inFlight, pool, gate, loads
                );

            CompletableFuture<String> b =
                getOrLoad(
                    "A", inFlight, pool, gate, loads
                );

            System.out.println("sameFuture=" +
                (a == b));

            gate.countDown();

            System.out.println("result=" +
                a.get(3, TimeUnit.SECONDS));

            System.out.println("loads=" +
                loads.get());
        } finally {
            gate.countDown();
            pool.shutdownNow();
        }
    }
}
```

```bash
javac SingleFlightDemo.java
java SingleFlightDemo
```

Verified stdout:

```text
sameFuture=true
result=value-A
loads=1
```

**Explanation:** Two requests for the same key attach to the same future `a`/`b` while work is in progress, so only one load is scheduled. `putIfAbsent` finishes quickly and does not hold a map callback while waiting on the gate.

**Important limitations of the example:**

1. This is **single-flight for an in-progress task**, **not a long-lived cache of successful results**. Once the task completes, `inFlight.remove(key,candidate)` allows a new request to start loading again.
2. `remove(key,candidate)` is conditional removal, preventing accidental removal of a newer future for the same key if the mapping changed.
3. If the task fails, the future completes exceptionally; cleanup lets a later invocation retry. However, retries must have backoff and limits as required.
4. Callers holding the completed future still receive that run's result/exception, even though the entry was removed from the map.
5. The timeout in `a.get(...)` **only limits waiting on the caller**. To control real HTTP work, configure timeouts in the HTTP/database client and manage cancellation/circuit breakers outside the map.
6. `CompletableFuture.complete` may trigger dependent actions; in real systems consider the executor and cost of downstream handlers so unrelated side-effect callbacks do not run unexpectedly inside a critical synchronized region.
7. The demo intentionally uses a latch to ensure both requests arrive **before the load completes**; it is not a production pattern as-is.

For complex caching requirements like TTL, refresh, cross-instance deduplication, memory limits, and metrics, a maintained cache library may be a better fit than implementing every policy manually over `ConcurrentHashMap`.

## 15. Avoiding deadlocks from lock-ordering and cross-dependencies

Beyond direct recursion, a callback can deadlock if it waits for a lock or a result that must be published by another thread waiting to update the map. Example of a dangerous lock order:

```text
Thread A:
  map.compute("A", callback)
    -> waits for externalLock

Thread B:
  holds externalLock
    -> waits for map update on key A
```

If A holds internal synchronization state while waiting on the external lock and B holds the external lock while waiting on A, the two threads can stall permanently.

You do not need code tied to the bin/lock implementation of a particular JDK version to recognize the risk: the rule is **never block waiting on another resource inside a remapping function** and **never perform nested updates on the same map**.

If the application has multiple resources that must be updated atomically together, design explicit lock ordering/transactions. `ConcurrentHashMap.compute` is only a tool for updating per-key mappings, **not a multi-resource transaction system**.

## 16. Time limits: designing, measuring, and controlling

There is no global threshold like "every callback must be under 1 ms" enforced by the Java API. "Short" is an engineering guideline: evaluate workload, map scale, update frequency, key distribution, and latency requirements.

Appropriate measures:

- **Measure operation latency** before/after `map.compute(...)` outside the callback.
- Monitor percentiles (p50, p95, p99), tail spikes, and throughput under hot-key contention.
- Track CPU and allocations of the computation; avoid allocating very large objects inside callbacks.
- Use thread dumps/JFR to spot waiting threads and lock contention during incidents.
- Test "hot" keys updated by many threads, not just uniformly spread keys.
- When a callback needs heavy computation, compute beforehand outside the map and **only validate/publish quickly** inside the callback, with stale-data protection.
- When I/O has a deadline, set real timeouts on the client/database and manage cancellation and retries at the I/O layer.
- For non-idempotent side effects, use idempotency keys, outbox/transactions, or appropriate domain mechanisms.

**Do not look at `get` latency and conclude `compute` is just as fast.** `get` and update/remapping have different synchronization characteristics. Benchmarks must reflect real key-collision frequency and workload distribution, not just a single-threaded microbenchmark.

## 17. Mutable values are not made thread-safe by the map alone

This is a common misconception:

```java
// Anti-pattern when multiple threads update the same list.
ConcurrentHashMap<String, ArrayList<String>> map =
    new ConcurrentHashMap<>();

map.computeIfAbsent(
    "events", k -> new ArrayList<>()
).add("newEvent");
```

Inserting the `ArrayList` into the map is atomic at the mapping-creation step, **but `ArrayList.add` afterward is not synchronized by the map**. Threads can concurrently mutate the list and cause races.

Options:

- Use an immutable value and update atomically via `map.compute(key, (k,old)->newImmutableValue)`.
- Use a thread-safe value structure suited to the task, such as `LongAdder` for counters.
- Use a concurrent queue/collection when its guarantees match requirements.
- For invariants across multiple fields inside a value, design value-level synchronization/transactions or use immutable snapshots.

**Distinguish:** A callback having no map side effects ≠ all operations on the returned object being automatically atomic.

## 18. Subtle anti-patterns

### 18.1. Sending a message inside compute and assuming no duplicates

`computeIfAbsent` only guarantees one callback per invocation when the key is absent; if the callback throws an exception or returns null, a later invocation can run again. Sending a message is an external side effect that is not rolled back.

### 18.2. Calling `map.compute` to "lock" the entire map state

`compute` is only atomic for the target mapping; it does not create a transaction across all keys. Threads can observe updates on other keys at different instants.

### 18.3. Putting a timeout on the caller and believing the callback stopped

`Future.get(timeout)` can time out while the actual task continues running. External resource changes can still occur, and the map's update state still depends on the callback completing.

### 18.4. Calling back into the same map inside a callback to "ensure consistency"

Violates the contract; may be detected and throw `IllegalStateException`, or risk infinite waiting/cross-dependencies.

### 18.5. Counting side effects by callbacks and calling it exactly-once

Exactly once **per eligible invocation** of one specific implementation does not mean exactly-once across the whole application, across retries, crashes, failovers, or multiple nodes.

### 18.6. Using slow I/O callbacks because "only one thread loads"

It may curb duplicate loads for one key, but at the cost of contention and high latency in the map. For slow/remote work, use a single-flight future or cache loader that separates scheduling from the critical section.

### 18.7. Using the `ConcurrentMap` interface to assert callbacks are never retried

You must know the concrete implementation; default interface methods may retry under contention.

### 18.8. Returning null as if storing "no data"

`ConcurrentHashMap` does not store null values. `computeIfAbsent` returning null leaves the key absent, so subsequent calls keep recomputing.

### 18.9. Assuming exceptions roll back emails/DB writes too

Only the mapping in the map has the preserve/no-create contract when a callback throws. External I/O already executed may be impossible to roll back.

### 18.10. Using synchronous logging inside hot callbacks

Loggers can block on disk/network or internal locks, lengthening the critical section; collect metrics/traces outside the callback when possible.

### 18.11. Using `Map.get` then `Map.put` to increment a counter

Not atomic; updates can be lost under contention.

### 18.12. Using `LongAdder.sum` as an atomic snapshot while increments are active

`sum` is suitable for statistical metrics; under concurrent updates it is not a transactional snapshot.

### 18.13. Sharing an `ArrayList` in V and thinking CHM protects the list

CHM protects the mapping; mutable objects inside need their own thread-safety.

### 18.14. Using `compute` to publish stale I/O results without checking version

While I/O runs, state can change. When publishing, apply conditions (e.g., CAS/replace/short `compute` with expected version) if the business logic must prevent overwriting fresher data.

### 18.15. Putting side effects in `merge` thinking the callback always runs

When the key is absent, `merge` inserts the value directly without calling the remapping function. Business logic placed in the callback can be **completely skipped** on the absent branch.

### 18.16. Catching `IllegalStateException` and treating recursion as valid

The exception indicates contract-violating code; the implementation only detects some cases. Fix the design instead of using exceptions for control flow.

## 19. Deciding which API to use

| Goal | Appropriate approach | What to avoid |
| --- | --- | --- |
| Fast value creation when key is absent | `computeIfAbsent` with a short constructor | HTTP/DB calls inside the callback |
| Updating a per-key counter | Pure `compute` or `LongAdder` | `get` + `put` |
| Combining two numbers by key | `merge(k, delta, Integer::sum)` | Side effects in remapping |
| Updating only when key is present | `computeIfPresent` | Assuming callback runs when absent |
| Initializing a mutable concurrent counter | `computeIfAbsent(k,new LongAdder()).increment()` | Unsynchronized `ArrayList`/`int[]` mutations |
| Remote load where duplicates are acceptable | I/O outside map + `putIfAbsent` | Holding critical section while waiting on network |
| Deduplicated remote load within one JVM | In-flight `CompletableFuture` + `putIfAbsent` | Sleep/await inside compute callback |
| Multi-key update with shared invariant | Explicit state/lock/transaction model | Treating single-key compute as a multi-key transaction |
| Exactly-once email/payment delivery | Idempotency/transaction/outbox | Treating map callback as the source of exactly-once guarantee |
| Bounding HTTP call duration | HTTP client timeout / circuit breaker | Relying solely on `Future.get(timeout)` around compute |

**Note:** `computeIfAbsent(k,new LongAdder()).increment()` in the table is shorthand for the idea, not full Java syntax. The valid syntax is `computeIfAbsent(k, key -> new LongAdder()).increment()`.

## 20. Production checklist

Before deploying a `ConcurrentHashMap.compute*` or `merge` call on a hot path, verify:

1. Does the mapping/remapping function perform I/O, sleep, await, join, or acquire external locks?
2. Does the callback update the same map (any key) or invoke `compute` recursively?
3. Are CPU/memory costs reasonably bounded by input and production load?
4. Are there side effects like email, DB writes, event publishing, slow metrics, or shared mutable objects?
5. If the callback returns null, can the application tolerate the key remaining absent/removed?
6. If the callback throws an exception, what happens to map state and external side effects?
7. With `merge`, is the absent-key branch (which skips the callback) handled properly?
8. Does the logic assume "per invocation" rather than "globally exactly once"?
9. If only a `Map`/`ConcurrentMap` interface is visible, has the actual implementation been checked?
10. When updating counters, have `get` + `put` races been avoided?
11. If holding mutable values, are those values appropriately thread-safe?
12. If using `LongAdder`, is it understood that `sum` is not an atomic snapshot during writes?
13. Has slow I/O been separated from the map's critical section?
14. Are client timeouts, caller deadlines, cancellation, and retries clearly distinguished?
15. Are task/queue/executor bounds in place to avoid spawning too many async loads?
16. With single-flight, does success need longer-term caching, and how are errors cleaned up/retried?
17. Is removing a newer future avoided via conditional `remove(key, oldFuture)`?
18. Is newer data protected against stale I/O results via version/CAS where needed?
19. Are there hot-key contention tests and thread dumps/JFR checks when latency is suspected?
20. Are there tests for callback throw/null, recursive updates, `merge` when absent, and repeated side effects?
21. Are secrets/personal data protected when logging errors from callbacks?
22. Are transactions/idempotency defined for workflows spanning map/DB/services?

## 21. Review questions

**Question 1.** Does `ConcurrentHashMap.computeIfAbsent` have a built-in timeout limit?

**Answer:** No. The callback should be short and simple; I/O and caller deadlines must be designed outside the map.

**Question 2.** May a `computeIfAbsent` callback update another key in the same map?

**Answer:** No. The contract forbids the callback from modifying the same map during computation.

**Question 3.** Does `computeIfAbsent` call the callback if the key already has a mapping?

**Answer:** No.

**Question 4.** Does "exactly once per invocation" mean an external email is sent only once across the entire system?

**Answer:** No. Another invocation can call the callback again, and email is not part of the map's transaction.

**Question 5.** What happens if the `computeIfAbsent` callback returns null?

**Answer:** No mapping is added. Subsequent invocations may continue calling the callback.

**Question 6.** What happens to the old mapping if a `compute` callback throws a RuntimeException?

**Answer:** It remains unchanged per `ConcurrentHashMap`'s contract; external side effects are not rolled back automatically.

**Question 7.** Does `merge` call the remapping function when the key is absent?

**Answer:** No; it inserts the supplied non-null value.

**Question 8.** How do `compute("k", (k,v)->v==null?1:v+1)` and `get` then `put` differ?

**Answer:** `compute` updates atomically per key; `get` + `put` suffers lost updates under multi-thread contention.

**Question 9.** Why is `LongAdder` typically created inside `computeIfAbsent` and `increment` called outside?

**Answer:** Mapping initialization is fast and atomic; the `LongAdder` object itself supports concurrent increments.

**Question 10.** Does `ConcurrentHashMap<String,ArrayList<String>>` make `ArrayList.add` thread-safe?

**Answer:** No. The map only protects the mapping; a mutable list needs separate synchronization.

**Question 11.** If a `Future.get(100ms)` times out, has the `compute` callback inside the task been canceled?

**Answer:** Not necessarily; the task may keep running. Even `cancel(true)` does not guarantee side effects are rolled back.

**Question 12.** When a callback calls `compute` recursively on the same map, will you always get `IllegalStateException`?

**Answer:** Not guaranteed; detection is best-effort. Even if an exception is thrown, the code still violates the contract.

**Question 13.** What is the risk of using `putIfAbsent` after an external HTTP load?

**Answer:** Multiple requests may all perform the load before only one value is inserted. If loading has side effects, separate idempotency/deduplication is required.

**Question 14.** How does an in-flight future differ from a long-lived result cache?

**Answer:** In-flight holds **work currently running**; once done, the entry may be removed. A cache retains results for future accesses according to TTL/invalidation.

**Question 15.** Why should heavy CPU callbacks still be avoided even without I/O blocking?

**Answer:** They can prolong map contention and increase latency for other updates.

**Question 16.** Can a single `compute` on key A act as an atomic transaction for both A and B?

**Answer:** No. `ConcurrentHashMap` atomicity does not cover multi-key invariants.

**Question 17.** When `LongAdder.sum()` runs concurrently with increments, is the figure an atomic snapshot?

**Answer:** No, `sum` does not promise an atomic snapshot while updates are occurring.

**Question 18.** When loading external data takes time, how do you avoid overwriting fresher state?

**Answer:** Publish with `putIfAbsent` when only absent insertion is allowed, or use version/CAS/`replace` or a short `compute` to verify state before updating.

## 22. Official documentation, still applicable

- [Oracle Java SE 26 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): contracts for `computeIfAbsent`, `computeIfPresent`, `compute`, `merge`, atomicity, short-callback warning, recursive updates, and `LongAdder`.
- [Oracle Java SE 27 — Map](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): semantics of `compute*`/`merge` on the `Map` interface and conditions on default implementations.
- [Oracle Java SE 26 — ConcurrentMap](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): contract and concurrent default implementations that may retry callbacks.
- [Oracle Java SE 26 — LongAdder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): counter distributing updates, characteristics of `sum()`.
- [Oracle Java SE 26 — CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async completion, exceptional completion, and task coordination.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): `get(timeout)` and `cancel`, limitations of cancellation.
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): thread execution/allocation and executor lifecycle management.

**Conclusion:** With `ConcurrentHashMap`, `computeIfAbsent`, `computeIfPresent`, `compute`, and `merge` are suited for **short, in-memory computations that do not re-update the same map and have no business side effects requiring exactly-once semantics**. Single-mapping atomicity does not cover HTTP/DB/email; caller timeouts do not automatically cancel callbacks. When slow I/O is needed, move the work outside the map, use `putIfAbsent`/single-flight futures, and define clear policies for deadlines, retries, idempotency, and stale results.
