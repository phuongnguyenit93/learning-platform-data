# putIfAbsent, conditional remove, and conditional replace

## 1. Why combine checking with updating?

In multi-threaded code, "check that something is true then modify" consisting of two calls usually does not form an atomic operation. For example:

```java
// Unsafe illustration if guaranteeing insertion only when absent is needed.
if (!map.containsKey(key)) {
    map.put(key, candidate);
}
```

Two threads may both see the key does not exist yet. Or after one thread reads an old value, another thread has already replaced it before the subsequent delete or write occurs.

The conditional operations of `ConcurrentMap` solve a specific group of scenarios: **checking the current condition and performing the corresponding modification in the same atomic operation**.

In the concurrent skip list module, we use them via `ConcurrentNavigableMap` with the `ConcurrentSkipListMap` implementation. Key ordering is still preserved, while conditional insertion, replacement, or removal adheres to the concurrency contract. See [ConcurrentMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentMap.html).

## 2. Contract and return value table

With `ConcurrentSkipListMap<K, V>`, keys and values stored in the map cannot be null:

| API | Condition to modify | Modification | Return value |
| --- | --- | --- | --- |
| `putIfAbsent(k, v)` | No mapping for k yet | Insert `k -> v` | Previous value, or null if just inserted |
| `remove(k, expected)` | Key exists and current value equals expected | Remove mapping | true if removed, false otherwise |
| `replace(k, expected, replacement)` | Key exists and current value equals expected | Replace with replacement | true if replaced, false otherwise |

Comparing the expected value uses the semantics of `equals`, without requiring two variables to point to the same object. The atomicity contract and result of each method are confirmed at [ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

The three calls do not have the same return type. In particular, `putIfAbsent` returns **V**, not boolean.

### putIfAbsent does not overwrite an existing value

If the map does not yet contain key 1:

```java
State previous = states.putIfAbsent(1, candidate);
boolean installed = previous == null;
```

In the example using `ConcurrentSkipListMap`, null means the call just succeeded in inserting. If a non-null value is returned, the map already had a mapping; that value is the result to inspect instead of assuming candidate was used.

### Conditional remove does not delete a newer state

If `RUNNING` was read, but before removing another thread changed it to `DONE`, `remove(key, expectedRunning)` will not remove the DONE mapping if the two states are not equal.

Replacing `remove(key, expected)` with `remove(key)` loses the expected-value guard.

### Conditional replace only replaces a still-matching state

`replace(key, expected, replacement)` succeeds when the current mapping still equals expected at that atomic operation. If it has changed or disappeared, it returns false and leaves the data untouched by that failed call.

Do not ignore the boolean and continue processing as though your update succeeded.

## 3. Distinguishing the two overloads of replace

Besides the three-argument overload, there is also:

```java
V replace(K key, V newValue);
```

The two-argument overload only requires **that the key currently exists**. It does not check whether the old value matches what the caller previously read.

| Call | Condition | Result |
| --- | --- | --- |
| `replace(k, newValue)` | k currently has a mapping | Returns old value; null if no mapping |
| `replace(k, expected, newValue)` | k has a mapping and value matches expected | Returns boolean |

Neither inserts automatically when the key is absent. If you need "insert if absent", that is the purpose of `putIfAbsent`. See [replace overloads in ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

## 4. Full example: state transition and rejecting stale operations

The file `ConditionalMapUpdates.java` runs on Java 17+.

The value is an immutable record containing `phase` and `version`. Two threads simultaneously try to transition key 1 from `NEW, version 0` to `RUNNING, version 1`. There is no operation resetting to NEW during the contention phase, so only one replace succeeds.

```java
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class ConditionalMapUpdates {
    private record State(String phase, long version) {}

    private static Thread claimant(
            ConcurrentNavigableMap<Integer, State> states,
            CountDownLatch start,
            AtomicInteger successfulClaims) {
        return new Thread(() -> {
            try {
                start.await();
                boolean changed = states.replace(
                        1, new State("NEW", 0), new State("RUNNING", 1));
                if (changed) {
                    successfulClaims.incrementAndGet();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
    }

    public static void main(String[] args) throws InterruptedException {
        ConcurrentNavigableMap<Integer, State> states =
                new ConcurrentSkipListMap<>();

        State previous = states.putIfAbsent(1, new State("NEW", 0));
        System.out.println("first insertion=" + (previous == null));
        previous = states.putIfAbsent(1, new State("OTHER", 99));
        System.out.println("second insertion=" + (previous == null));
        System.out.println("existing state=" + previous);

        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger successfulClaims = new AtomicInteger();
        Thread a = claimant(states, start, successfulClaims);
        Thread b = claimant(states, start, successfulClaims);
        a.start();
        b.start();
        start.countDown();
        a.join();
        b.join();

        if (successfulClaims.get() != 1) {
            throw new AssertionError("Exactly one claim was expected");
        }
        System.out.println("successful claims=" + successfulClaims.get());
        System.out.println("after claim=" + states.get(1));

        System.out.println("remove stale NEW="
                + states.remove(1, new State("NEW", 0)));
        System.out.println("finish expected RUNNING="
                + states.replace(1, new State("RUNNING", 1),
                                    new State("DONE", 2)));
        System.out.println("remove stale RUNNING="
                + states.remove(1, new State("RUNNING", 1)));
        System.out.println("remove expected DONE="
                + states.remove(1, new State("DONE", 2)));
        System.out.println("remove absent="
                + states.remove(1, new State("DONE", 2)));
        System.out.println("replace absent="
                + states.replace(1, new State("NEW", 3)));

        states.putIfAbsent(1, new State("NEW", 3));
        System.out.println("old version replace="
                + states.replace(1, new State("NEW", 0),
                                    new State("RUNNING", 1)));
        System.out.println("current version replace="
                + states.replace(1, new State("NEW", 3),
                                    new State("RUNNING", 4)));
        System.out.println("final state=" + states.get(1));
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 ConditionalMapUpdates.java
java ConditionalMapUpdates
```

Exact output:

```text
first insertion=true
second insertion=false
existing state=State[phase=NEW, version=0]
successful claims=1
after claim=State[phase=RUNNING, version=1]
remove stale NEW=false
finish expected RUNNING=true
remove stale RUNNING=false
remove expected DONE=true
remove absent=false
replace absent=null
old version replace=false
current version replace=true
final state=State[phase=RUNNING, version=4]
```

## 5. Explaining the mechanics of the example

### First insertion and duplicate insertion

The first time, key 1 is not present yet, so insertion succeeds. The second time proposes `OTHER,99` but does not overwrite `NEW,0`; the return value indicates the mapping already existed.

Checking whether the final map contains the key is not enough to know which call won. The program inspects the method return value directly.

### Two threads competing for one state transition

Each thread creates its own `new State("NEW", 0)` object as expected. They do not share the same reference with the stored object.

Records compare equal by their components, so expected still matches `NEW,0`. The first successful thread changes it to `RUNNING,1`; the other thread no longer sees a matching expected value and receives false.

The guarantee of a single transition comes from the atomic replace operation. `CountDownLatch` only coordinates the starting time for the threads, not replacing the map's atomicity mechanism. `AtomicInteger` is used to count results from both threads without introducing a race condition in the counter itself.

The program waits for both threads using `join()` before printing state and running the remaining steps. It does not depend on whether thread A or B is scheduled first by the CPU.

### Stale operations do not remove newer state

After becoming RUNNING, removing with expected NEW returns false. After transitioning to DONE, removing with expected RUNNING also returns false.

Removing with the right DONE succeeds; removing again when already absent returns false. The two-argument replace overload on an absent key returns null without inserting a new entry.

### Versions help distinguish two occurrences of the same state name

The key is then re-registered with `NEW,3`. A stale operation still remembering `NEW,0` cannot replace the new state, even though the phase name is likewise NEW.

When expected is the exact `NEW,3`, the transition to RUNNING,4 succeeds. This shows that the `equals` condition must contain enough information that the business rule needs to protect.

## 6. Limits of value comparison

If the value were only the String `"NEW"`, a history could be:

```text
NEW -> RUNNING -> NEW
```

One thread reads NEW from the first occurrence and slows down. When it tries `replace(key, "NEW", ...)`, the current value is NEW again, so the condition can match. The method only checks the current value; it does not automatically remember the history of having passed through RUNNING.

This is commonly known as the ABA problem (state returning to an old value). In models that require distinguishing generations, an immutable value paired with a dedicated version or generation ID helps clarify the condition.

The version is not auto-incremented by the map. The application must ensure the version-issuing rule is correct, included in equality, and never reuses an old version in a way that breaks distinction. The example uses small fixed numbers for illustration; a real system must also define rules for key recreation, restarts, and value-range exhaustion.

Do not use an expected object whose fields are continuously mutated outside the map. That makes the meaning of equality hard to control, and the map does not automatically synchronize internal changes to the value. Immutable values generally make reasoning about state transitions clearer.

## 7. Conditional failure is a normal branch

A false result can mean the key is absent or the current value no longer matches. Do not deduce the exact new state from the boolean alone.

The caller usually needs to choose one of the following paths depending on business logic:

- Stop because another thread already completed the desired work.
- Re-read the state to display or decide the next action.
- Recompute a new value from the freshly read state and retry with the new condition.
- Report a conflict or escalate to a broader coordination mechanism.

If retrying, you must understand what data the condition is being re-checked against. Looping forever with the same stale expected value will not resolve a conflict that has already occurred.

Do not perform an external side effect that is hard to undo and only afterward check whether replace succeeded. When using the update result to decide processing, only follow the success branch when true is actually received.

Even so, winning a state transition in the map does not by itself guarantee an off-map workflow runs exactly once across all process failures. Recovery and durability requirements belong to a separate layer of design.

## 8. putIfAbsent does not make initialization lazy

In the call:

```java
// Illustration: createValue() is evaluated before calling putIfAbsent.
Value previous = map.putIfAbsent(key, createValue());
```

Java must evaluate the `createValue()` argument before invoking the method. Thus two threads can still both construct candidate objects, even though only one candidate gets inserted.

If a candidate holds resources, the losing candidate's resources must be handled according to the application's ownership contract. Do not interpret "only one mapping is inserted" as "only one initialization occurs".

APIs such as `computeIfAbsent` serve a different expression, but the function-invocation contract depends on the implementation. Specifically, `ConcurrentSkipListMap` does not guarantee that the function is applied atomically exactly once only when absent. Do not move non-idempotent side effects into the function based on a wrong assumption. See [ConcurrentSkipListMap.computeIfAbsent](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html).

## 9. Guarantees that must not be overgeneralized

### Single-mapping atomicity is not a multi-key transaction

A successful `replace` only resolves a specific transition for one key. The sequence "subtract from key A then add to key B" is not automatically atomic across both keys.

Similarly, `get`, checking a condition outside the map, then `replace` does not turn all related conditions into one step. You must identify which data lies inside expected and which data remains outside the atomic update.

### Returning true does not lock the state forever

Immediately after a successful replace, another thread can perform a subsequent valid update. A true result confirms the call performed the modification according to its condition, not that it granted permanent ownership over the key.

### Atomicity belongs to the concurrent implementation contract

This lesson uses `ConcurrentSkipListMap` through the concurrent interface. Do not assume those guarantees apply merely because a regular map has a method with the same name.

Default methods on `Map` do not by default carry the same atomicity guarantees as the `ConcurrentMap` contract; a concurrent interface implementation must fulfill the required guarantees. See [ConcurrentMap and inherited methods](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentMap.html).

### Null and key ordering

`ConcurrentSkipListMap` does not store null keys or null values. `putIfAbsent` does not accept null as a valid candidate value; replace must also obey the class's parameter constraints.

Keys must be comparable according to natural ordering or a configured comparator. Update atomicity cannot fix a broken comparator or a key whose ordering fields are mutated while still in the map.

## 10. Testing and practice

A test suite should evaluate both the return value and the mapping after the operation:

1. Key absent: `putIfAbsent` inserts; conditional remove returns false; replace does not insert.
2. Key has value matching expected: remove or replace succeeds.
3. Key has value differing from expected: operation fails and does not overwrite the new value.
4. Two value objects with different references but equal: condition can still match.
5. Two threads simultaneously transitioning from one state, with no step resetting that state: only one succeeds.
6. Same phase but different version: stale expected must not modify the newer-generation state.
7. Candidate created but not inserted: verify resource ownership rules if applicable.

Exercise: add a phase where two threads concurrently attempt `remove(key, expected)` on a fixed mapping, with no thread re-registering during that phase. Count how many times true is returned and explain why only one removal succeeds. Then analyze what changes if a thread is allowed to re-insert the same value between the two remove attempts.
