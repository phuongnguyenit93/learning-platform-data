# Distinguishing incrementAndGet from getAndIncrement

## 1. Both increment by one, yet return two different values

`AtomicInteger` provides two increment methods that are very easy to confuse:

- `incrementAndGet()` increments the current value by one and then returns **the new value**.
- `getAndIncrement()` returns **the current value before incrementing**, and then increments the value by one.

If the initial value is 10:

| Method | Stored value after call | Return value |
| --- | ---: | ---: |
| `incrementAndGet()` | 11 | 11 |
| `getAndIncrement()` | 11 | 10 |

Both perform the increment atomically. The difference lies in the result the caller receives, not in the final value of the variable.

You can remember this by analogy with operators on ordinary integer variables:

- `incrementAndGet()` has semantics like *pre-increment*: increment first, use the new value.
- `getAndIncrement()` has semantics like *post-increment*: use the old value, then increment.

This is a comparison of result semantics. Java does not overload the `++` operator for AtomicInteger objects; call the appropriate atomic method instead of unboxing the value into an `int` and incrementing it.

This lesson belongs to the Atomic Variables chapter of the JAVA_VERSION_JAVA5 module. AtomicInteger and increment/decrement operations have existed since Java 5 and remain useful in modern Java when an integer value needs to be updated across multiple threads.

After this lesson, you can:

- State the exact return value and stored value of both methods.
- Choose the right method for counters, sequences, and ID allocation.
- Explain why both are atomic when called concurrently by multiple threads.
- Distinguish return values from log output order or thread completion order.
- Use AtomicLong when the value range needs to be wider than `int`.
- Understand overflow and the limits of atomic variables.
- Identify the bug when replacing an atomic operation with `get` followed by `set`.
- Know when a single atomic variable is insufficient to protect a multi-field invariant.

## 2. Small example with a known initial value

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class IncrementReturnValueDemo {
    public static void main(String[] args) {
        AtomicInteger first = new AtomicInteger(10);
        int oldValue = first.getAndIncrement();

        System.out.println(oldValue); // 10
        System.out.println(first.get()); // 11

        AtomicInteger second = new AtomicInteger(10);
        int newValue = second.incrementAndGet();

        System.out.println(newValue); // 11
        System.out.println(second.get()); // 11
    }
}
~~~

Both objects start from the same value 10 and both end at 11. However, `oldValue` receives 10, while `newValue` receives 11.

If you only care about the state after incrementing, both are suitable. If the caller needs to use the result of the increment itself, the choice of method determines the meaning of the receiving variable.

## 3. Interpretation via pre-increment and post-increment

With a local `int` variable not shared among threads:

~~~java
int value = 10;

int oldValue = value++;
// oldValue = 10, value = 11

int newValue = ++value;
// newValue = 12, value = 12
~~~

The two operators on a regular `int` variable do not automatically provide atomicity when the variable is shared across threads. They only help illustrate the rule for getting the old or new value.

With AtomicInteger, the corresponding code is:

~~~java
AtomicInteger counter = new AtomicInteger(10);

int old = counter.getAndIncrement(); // 10, counter thành 11
int updated = counter.incrementAndGet(); // counter thành 12, trả 12
~~~

Do not write code that reads the value out and increments a local variable:

~~~java
int value = counter.get();
value++;
counter.set(value);
~~~

If two threads execute this snippet simultaneously, both can read the same value and write back the same result. One increment is lost. Use `getAndIncrement()` or `incrementAndGet()` so that the read-modify-write is one atomic operation.

## 4. Choosing a method by business meaning

The simplest way to choose is to ask: does the caller need the value before or after incrementing?

| Business need | Usually chosen | Why |
| --- | --- | --- |
| Issue sequences starting from 0, using current number as ID and advancing to next | `getAndIncrement()` | Caller receives old value to assign to current object |
| Increment count and display the new count | `incrementAndGet()` | Caller receives post-update count |
| Number sequentially starting from 1 | `incrementAndGet()` if counter starts at 0 | First call returns 1 |
| Take current slot and reserve next slot for later | `getAndIncrement()` | First call returns 0 if initialized to 0 |
| Only need to increment, result unused | Both perform increment; choose whichever expresses code intent clearest | Return value can be ignored |

ID allocation example:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class IdGenerator {
    private final AtomicLong nextId = new AtomicLong(1L);

    public long nextId() {
        return nextId.getAndIncrement();
    }
}
~~~

The first call returns 1, the next returns 2. After each call, `nextId` has already been incremented to reserve the next allocation. The field name `nextId` also helps readers understand it holds the next ID to be issued.

If `incrementAndGet()` were used with an initial value of 1, the first call would return 2. This is not an API bug; it is a difference in initialization convention and return value.

## 5. Using incrementAndGet for counters needing the new value

For a counter of received requests, if you want to increment and then record the new total, use `incrementAndGet()`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestCounter {
    private final AtomicInteger received = new AtomicInteger();

    public int recordRequest() {
        int total = received.incrementAndGet();
        reportTotal(total);
        return total;
    }

    private void reportTotal(int total) {
        System.out.println("received=" + total);
    }
}
~~~

The return value is the count after incrementing. If the counter starts at 0, the first request receives 1.

If replaced with `getAndIncrement()`, the first request would receive 0. The value stored in the counter is still 1. Therefore, when displaying "total requests received", the new value is usually needed.

However, if multiple threads call `recordRequest()` concurrently, the return values may be 1, 2, 3... in the atomic order of increments, but the order of log lines may differ from that order. A thread receiving 1 might be paused before logging, while a thread receiving 2 logs first.

Do not rely on the appearance order of logs to infer the order of increments.

## 6. Both methods are atomic with multiple threads

Suppose two threads simultaneously call `getAndIncrement()` on an AtomicInteger initially equal to 5. Each operation has a linearization point at which the increment is considered to occur atomically.

One valid outcome:

| Thread | Return value | Value after operation |
| --- | ---: | ---: |
| Thread A | 5 | 6 |
| Thread B | 6 | 7 |

Or the reverse order:

| Thread | Return value | Value after operation |
| --- | ---: | ---: |
| Thread B | 5 | 6 |
| Thread A | 6 | 7 |

Two threads will not both receive the same old value 5 from two successful increments on the same AtomicInteger. The operations are ordered consistently, even though thread start or completion times may interleave.

With `incrementAndGet()`, if initially 5, the two return values will be 6 and 7 in atomic order. With `getAndIncrement()`, the two return values will be 5 and 6.

What is guaranteed is atomicity of the operation on that variable. It does not guarantee:

- Whichever thread starts first receives the smaller number.
- Whichever thread receives the smaller number finishes the method first.
- Logs or side effects after the increment occur in value order.
- Multiple related variables are updated as a transaction.

## 7. Multithreaded example issuing unique sequences

The following example shows how `getAndIncrement()` can issue distinct numbers to multiple workers. Each worker only takes one sequence; storing results is simplified to focus on the increment.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrentSequenceDemo {
    private final AtomicInteger sequence = new AtomicInteger(100);

    public int next() {
        return sequence.getAndIncrement();
    }

    public static void main(String[] args) throws Exception {
        final ConcurrentSequenceDemo generator =
                new ConcurrentSequenceDemo();

        Runnable worker = new Runnable() {
            public void run() {
                int id = generator.next();
                System.out.println(
                        Thread.currentThread().getName() + " -> " + id);
            }
        };

        Thread first = new Thread(worker, "worker-1");
        Thread second = new Thread(worker, "worker-2");
        Thread third = new Thread(worker, "worker-3");

        first.start();
        second.start();
        third.start();

        first.join();
        second.join();
        third.join();
    }
}
~~~

IDs 100, 101, and 102 are each issued exactly once in this run. Log lines may appear in a different order, e.g., the worker receiving 102 prints before the worker receiving 100. That does not break sequence uniqueness.

If IDs need to persist across JVM restarts, an in-memory AtomicInteger is insufficient. A sequence stored in a database, an ID-issuing service, or an appropriate persistence mechanism is needed. Atomic variables only coordinate threads within the same process and on the same object.

## 8. Using AtomicLong when a larger value range is needed

`AtomicInteger` has a 32-bit signed range. When the number of increments may exceed the `int` limit or the sequence needs a wider range, use `AtomicLong`.

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class LongSequence {
    private final AtomicLong sequence = new AtomicLong(1L);

    public long allocate() {
        return sequence.getAndIncrement();
    }

    public long incrementedCount() {
        return sequence.incrementAndGet();
    }
}
~~~

The difference between the two methods remains unchanged:

- `getAndIncrement()` returns the old `long` value, then increments.
- `incrementAndGet()` increments, then returns the new `long` value.

Choosing AtomicLong does not make incrementing "safer" in any other sense; it only widens the representation range. If the value exceeds `Long.MAX_VALUE`, `long` increments overflow according to Java integer rules and wrap around to negative values. AtomicLong does not automatically throw an exception on overflow.

If overflow is not allowed in business logic, limits must be checked and behavior defined before issuing a value. A separate `get` check followed by an increment can race; a CAS loop or a lock is needed to check and update within the same critical section.

## 9. The return value is not a snapshot of state when the caller uses it

Suppose thread A calls `int value = counter.incrementAndGet()` and receives 11. Immediately afterward, thread B can increment `counter` to 12 before A calls `counter.get()`.

Therefore:

- `value` remains 11, the result of A's own increment.
- `counter.get()` may return 12 or a newer value if other threads keep incrementing.
- Do not assume the return value is still the current value of the counter when the caller uses it later.

Similarly, `getAndIncrement()` returns the old value at its operation point, without guaranteeing that value is still current after the method returns.

If business logic needs a consistent snapshot of multiple variables at the same moment, a single AtomicInteger does not provide that snapshot. Use a lock protecting the entire state or design an immutable state published atomically.

## 10. Do not replace atomic increment with get followed by set

A common mistake is writing:

~~~java
int current = counter.get();
counter.set(current + 1);
~~~

These are two separate operations. Two threads can both read 10 and both write 11. The final result is 11 despite two calls, instead of 12.

`incrementAndGet()` and `getAndIncrement()` perform atomic updates, typically based on compare-and-set (CAS) or the corresponding JVM/platform atomic primitive. The caller does not need to manually assemble get, add, and set.

If incrementing by a value other than 1 is needed, `addAndGet(delta)` or `getAndAdd(delta)` can be used:

~~~java
AtomicInteger total = new AtomicInteger(10);

int newTotal = total.addAndGet(5); // 15
int oldTotal = total.getAndAdd(3); // 15, total thành 18
~~~

These two addition methods also follow the respective old/new return value rule. They are useful when updating counters by batch size or item count.

## 11. CAS loop for conditional updates

Sometimes you are not merely incrementing by one. The caller needs to compute a new value based on the old value and then update if the state has not been modified by another thread. `compareAndSet(expected, update)` can be used in a loop:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedCounter {
    private final AtomicInteger value = new AtomicInteger();

    public boolean tryIncrement(int limit) {
        for (;;) {
            int current = value.get();

            if (current >= limit) {
                return false;
            }

            int next = current + 1;
            if (value.compareAndSet(current, next)) {
                return true;
            }
        }
    }
}
~~~

CAS updates only if the current value still equals `current`. If another thread changes it first, `compareAndSet` returns `false` and the loop reads the new state again.

In the example, the limit check and update are bound together by the CAS loop. If you only wrote:

~~~java
if (value.get() < limit) {
    value.incrementAndGet();
}
~~~

multiple threads could see remaining capacity simultaneously and increment past `limit`.

A CAS loop must be short and must not perform side effects before CAS succeeds. If it sends an email, writes to a database, or increments another counter before CAS, loop retries can execute side effects multiple times.

## 12. Atomic variables protect one value, not multi-field invariants automatically

For example, a system has `successCount` and `failureCount`. Each variable uses AtomicInteger so each individual increment is atomic. However, if a report needs to read both values in a single snapshot, two `get()` calls may occur at different moments while another thread updates.

Similarly, a money transfer needs to check balance, then decrease balance and increase ledger count. Simply replacing balance with AtomicLong does not turn the whole workflow into a transaction.

| Need | Is AtomicInteger/AtomicLong enough? |
| --- | --- |
| Increment an independent counter | Yes |
| Issue unique sequences within one JVM | Yes, if not reset and not overflowing per business rules |
| Check a limit then increment the same value | Can use a CAS loop |
| Update two counters that must always match each other | No, requires a lock or composite atomic state |
| Read a consistent snapshot of multiple fields | No, requires a synchronization protocol |
| Update a complex object with multi-step rollback | No, requires an appropriate transaction/lock |

When an invariant spans multiple fields, use a lock protecting all fields and all related operations. Do not place each field in an AtomicInteger and assume all are updated as one unit.

## 13. Memory visibility of atomic operations

Atomic variables in `java.util.concurrent.atomic` provide memory effects corresponding to volatile operations. One thread updating an atomic variable and another thread reading the same variable can observe the published value according to the API's memory contract.

However, visibility of one atomic variable does not mean every other referenced object or related field is automatically thread-safe. If thread A updates several regular fields and then only increments an AtomicInteger, thread B reading those fields needs an appropriate publication/synchronization relationship in the proper order.

Use atomic operations for the state they represent. If an atomic variable serves as a publication flag for an immutable object that was fully initialized before publication, the design must ensure object writes occur before the atomic publish operation and readers use a corresponding acquire mechanism to read. For complex state, locks are often easier to reason about and review.

## 14. Overflow, reset, and counter lifecycle

Increments on AtomicInteger and AtomicLong follow Java signed integer arithmetic. When exceeding the representation range, values wrap around; the API does not automatically detect that business logic has exhausted the sequence.

Questions to answer:

- How many times can the counter increment during the JVM's lifetime?
- Is resetting the counter allowed while workers are still issuing numbers?
- Must IDs be unique across restarts or across multiple instances?
- If the sequence reaches the limit, return an error, switch epochs, or use another ID?
- Is any thread allowed to call `set()` to change the sequence while it is being issued?

Resetting a counter in use by multiple threads can cause previously issued values to be reused. If IDs must be unique, do not reset arbitrarily. If distributed or persistent ID allocation is needed, choose a mechanism with the corresponding guarantee scope.

## 15. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Mistakenly thinking `getAndIncrement()` returns the new value | Wrong sequence assigned or display off by one | Remember it returns the value before incrementing |
| Mistakenly thinking `incrementAndGet()` returns the old value | First ID is shifted relative to desired convention | Remember it returns the value after incrementing |
| Using `get()` then `set(current + 1)` | Lost updates when multiple threads increment concurrently | Use atomic increment or CAS |
| Using AtomicInteger when a range larger than `int` is needed | Overflows earlier than expected | Use AtomicLong and still define an overflow policy |
| Thinking log lines reflect increment order | Logs can interleave per thread scheduling | Distinguish atomic order from side-effect order |
| Thinking an atomic counter makes all related fields thread-safe | Multi-field invariants can be broken | Use locks/composite state |
| Thinking `get()` right after increment always reads the value just returned | Another thread can update in between | Use the return value of the operation itself |
| Resetting counter while issuing IDs | Can reuse IDs | Define lifecycle and uniqueness clearly |
| CAS loop having side effects before CAS succeeds | Retries cause repeated side effects | Commit side effects only after CAS succeeds |
| Not checking overflow | Sequence can wrap around | Check limits with an appropriate atomic protocol |

## 16. Practice exercises

A system needs to issue order numbers within a single process. The counter starts at 1. Each request must receive a unique number, and then the system displays the issued order number.

~~~java
AtomicLong orderSequence = new AtomicLong(1L);
~~~

**Questions:**

1. Should `getAndIncrement()` or `incrementAndGet()` be called so the first request receives 1?
2. If `incrementAndGet()` is used with initial value 1, what number does the first request receive?
3. If two threads call concurrently, why do they not receive the same sequence from one AtomicLong?
4. If the thread receiving 1 is delayed before logging, can the thread receiving 2 log first?
5. If you need to display the total sequences issued after each request, should you take the old or new value?
6. If the process restarts, does an AtomicLong on the heap guarantee IDs continue from the previous number?
7. If you want to cap the sequence at a maximum value, why is `if (get() < max) incrementAndGet()` unsafe?
8. If two fields must always be updated synchronously, is a single AtomicLong sufficient?

### Suggested answers

1. Use `getAndIncrement()`; the first call returns 1 and then the counter becomes 2.
2. Returns 2 because `incrementAndGet` increments before returning.
3. Each increment is atomic and ordered at a linearization point on the same object.
4. Yes. Log order is not atomic operation order.
5. Use `incrementAndGet()` if you want to display the new count after issuing.
6. No. AtomicLong exists only in process memory; you need persistent sequence storage or an ID-issuing service.
7. Two threads can both see a value less than `max` and both increment; a CAS loop or lock is required.
8. No. A lock or a composite state updated atomically under the appropriate contract is needed.

## 17. Method selection checklist

Before calling an atomic increment, ask yourself:

1. **Value caller needs:** the value before or after incrementing?
2. **Initialization convention:** does the counter start at 0 or 1?
3. **Meaning of receiving variable:** issued sequence, new count, or just increment side effect?
4. **Concurrency:** do all threads use the same AtomicInteger/AtomicLong?
5. **Uniqueness:** must IDs be unique within an object, a JVM, or across multiple instances?
6. **Overflow:** is the `int`/`long` range sufficient for the data's lifecycle?
7. **Reset:** does any operation reset the counter while threads are still using it?
8. **Compound invariant:** must any other field change alongside the counter?
9. **Side effect:** can logs, database writes, or callbacks complete in a different order than the atomic order?
10. **Appropriate API:** does increment, add, compareAndSet, or a lock reflect the right contract?

`getAndIncrement()` returns the old value then increments; `incrementAndGet()` increments then returns the new value. Both perform an atomic increment on the same variable, so the difference determines the value the caller uses rather than the final value of the counter. Use `getAndIncrement` for sequences needing the current value, `incrementAndGet` for counts needing the post-update value, and use locks or CAS when business logic requires limit checks or maintaining invariants beyond a single variable. These principles still apply directly when using AtomicInteger and AtomicLong in modern Java.
