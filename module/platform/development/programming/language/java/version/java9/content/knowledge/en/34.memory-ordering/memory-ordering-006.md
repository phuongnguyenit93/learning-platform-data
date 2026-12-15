# Acquire and Release Variants of Update Operations

`VarHandle` in Java 9 provides atomic read-modify-write (*atomic RMW*) operations along with multiple memory access modes. For update operations, in addition to the default variant with volatile semantics, the API also offers **acquire** and **release** variants such as `getAndAddAcquire()`, `getAndAddRelease()`, `getAndSetAcquire()`, `getAndSetRelease()`, `compareAndExchangeAcquire()`, and `compareAndExchangeRelease()`.

The key distinction to keep separate is **the atomicity of the update operation** versus **the memory ordering the operation establishes**. The `Acquire` or `Release` suffix changes ordering semantics; it does not turn an atomic update operation into a non-atomic one. Conversely, it also does not provide full bidirectional ordering like the default volatile variant.

## Objectives

- Understand acquire and release in the Java Memory Model.
- Distinguish acquire/release from volatile semantics.
- Use acquire/release variants of read-modify-write operations.
- Understand `getAndAddAcquire/Release()` and `getAndSetAcquire/Release()`.
- Use `compareAndExchangeAcquire/Release()` for conditional updates.
- Recognize `weakCompareAndSetAcquire/Release()` and the possibility of spurious failure.
- Choose the appropriate mode according to the direction of data transfer between threads.

## 1. Separating Atomicity from Memory Ordering

A read-modify-write operation reads the current value, computes the new value, and writes it back as an atomic operation with respect to competing threads. For example:

~~~java
int previous = (int) COUNTER.getAndAdd(1);
~~~

The old value is returned, while the variable is incremented by one. Two threads calling this operation concurrently do not suffer lost updates as they would with an ordinary `counter++`.

Memory ordering is a separate question: in what order can other reads/writes before or after the update operation be observed across threads? `VarHandle` lets you select the required ordering level.

| Component | Question to Answer |
| --- | --- |
| Atomicity | Can other threads interleave between the read part and the write part of the update operation? |
| Acquire/release/volatile ordering | How are other memory accesses before or after the operation ordered? |

Thus, `getAndAddAcquire()` is still an atomic addition; `getAndAddRelease()` is as well. The difference lies in the memory ordering constraints.

## 2. What Do Acquire and Release Mean?

### 2.1. Acquire

Acquire is ordering on the trailing side of the operation. Memory accesses after the acquire cannot move before the acquire in a way that violates memory semantics.

Acquire is typically used on the reading/consuming side: a thread observes state published by another thread, and then reads the data that the other thread prepared earlier.

For example, a reader reads a flag via `getAcquire()`; when it observes the value written by a publisher using release, subsequent payload reads can see the published data.

### 2.2. Release

Release is ordering on the leading side of the operation. Memory accesses before the release cannot move after the release in a way that violates memory semantics.

Release is typically used on the writing/publishing side: a thread prepares data, then performs a release operation to announce the new state. The reader uses a corresponding acquire operation to observe that state.

### 2.3. Comparison with volatile

| Mode | Main Constraint | Common Usage Direction |
| --- | --- | --- |
| Plain | Creates no inter-thread ordering | Thread-confined or already protected by other synchronization |
| Acquire | Protects accesses after the operation | Reading/consuming side of published data |
| Release | Protects accesses before the operation | Writing/publishing side of data |
| Volatile | Has both acquire and release ordering | When full volatile semantics are needed |

Unsuffixed variants such as `getAndAdd()` or `compareAndExchange()` use volatile memory semantics. The `Acquire` variant provides only acquire ordering; the `Release` variant provides only release ordering. Do not treat these two variants as synonyms or arbitrary replacements for volatile.

## 3. Acquire/Release Variants of Update Operations

`VarHandle` provides the following operation groups with corresponding memory mode variants:

| Operation Group | Default Volatile | Acquire | Release |
| --- | --- | --- | --- |
| Swap value | `getAndSet()` | `getAndSetAcquire()` | `getAndSetRelease()` |
| Add value | `getAndAdd()` | `getAndAddAcquire()` | `getAndAddRelease()` |
| Bitwise AND | `getAndBitwiseAnd()` | `getAndBitwiseAndAcquire()` | `getAndBitwiseAndRelease()` |
| Bitwise OR | `getAndBitwiseOr()` | `getAndBitwiseOrAcquire()` | `getAndBitwiseOrRelease()` |
| Bitwise XOR | `getAndBitwiseXor()` | `getAndBitwiseXorAcquire()` | `getAndBitwiseXorRelease()` |
| Compare-and-exchange | `compareAndExchange()` | `compareAndExchangeAcquire()` | `compareAndExchangeRelease()` |

`weakCompareAndSet()` also has `weakCompareAndSetAcquire()` and `weakCompareAndSetRelease()` variants; additionally, Java 9 provides `weakCompareAndSetPlain()`.

Not every operation applies to every variable type. For example, addition applies only to numeric types supported by `VarHandle`; bitwise operations apply only to appropriate integer types. Use `isAccessModeSupported()` if you need to check a mode on a specific handle.

## 4. getAndAddAcquire() and getAndAddRelease()

`getAndAddAcquire(delta)` adds `delta` to the variable and returns the pre-update value. The entire read-modify-write is atomic and has acquire semantics.

~~~java
int previous = (int) COUNTER.getAndAddAcquire(2);
~~~

Acquire ordering is useful when the result of the update operation is used to recognize that state has been published and subsequent accesses must stay after the acquire operation.

`getAndAddRelease(delta)` performs the same atomic update but with release semantics:

~~~java
int previous = (int) COUNTER.getAndAddRelease(3);
~~~

Release ordering is useful when writes prior to the update operation need to be published before the state/counter is updated.

### 4.1. Return Value

Both variants return the old value before addition:

~~~java
int oldValue = (int) COUNTER.getAndAddRelease(5);
int newValue = oldValue + 5;
~~~

The return value is the value prior to the update, not the new value. If you need to re-read the post-update value, you can perform a separate read with an appropriate memory mode.

### 4.2. Atomicity Does Not Mean Bidirectional Ordering

`getAndAddAcquire()` does not automatically provide release ordering for accesses prior to the operation. `getAndAddRelease()` does not automatically provide acquire ordering for accesses after the operation. If the algorithm needs both directions, use the default volatile variant or design an explicit protocol with separate acquire/release operations.

## 5. getAndSetAcquire() and getAndSetRelease()

`getAndSet()` atomically replaces the current value with a new value and returns the old value. Two ordering variants:

~~~java
int oldAcquire = (int) STATE.getAndSetAcquire(READY);
int oldRelease = (int) STATE.getAndSetRelease(DONE);
~~~

- `getAndSetAcquire()` has acquire semantics; suitable when retrieving the old value and ensuring subsequent accesses do not precede the operation.
- `getAndSetRelease()` has release semantics; suitable when publishing prior writes along with updating the state.

Publication example: the writer prepares `payload` and then calls `getAndSetRelease(true)` on the flag. The reader uses `getAcquire()` to wait for the flag and then reads `payload`. The flag update is atomic; release/acquire provides the ordering needed for `payload`.

## 6. compareAndExchangeAcquire() and compareAndExchangeRelease()

`compareAndExchange(expected, newValue)` is an atomic compare-and-exchange operation. It reads the current value; if the value equals `expected`, it writes `newValue`. The method returns the **witness value** — the value observed before deciding whether to update.

~~~java
int witness = (int) STATE.compareAndExchangeRelease(0, 1);
if (witness == 0) {
    // Old value was 0 and the operation updated it to 1.
} else {
    // Value was not 0; no exchange occurred.
}
~~~

`compareAndExchangeAcquire()` uses acquire semantics. `compareAndExchangeRelease()` uses release semantics. Both still perform an atomic compare-and-exchange; the suffix specifies the ordering.

### 6.1. Comparison with compareAndSet()

| API | Return Value | Memory Semantics |
| --- | --- | --- |
| `compareAndSet(expected, update)` | `boolean` success/failure | Volatile |
| `compareAndExchange(expected, update)` | Witness value | Volatile |
| `compareAndExchangeAcquire(expected, update)` | Witness value | Acquire |
| `compareAndExchangeRelease(expected, update)` | Witness value | Release |

Java 9 does not provide strong `compareAndSetAcquire()` and `compareAndSetRelease()` methods. When a strong compare-and-exchange with one-way ordering is needed, use the `compareAndExchangeAcquire/Release()` variants and inspect the witness.

## 7. weakCompareAndSetAcquire() and weakCompareAndSetRelease()

`weakCompareAndSet()` returns a boolean but may fail spuriously (*spurious failure*): it can return `false` even when the current value equals `expected`. This distinguishes it from strong `compareAndSet()`.

Java 9 includes the variants:

- `weakCompareAndSetPlain(expected, update)`: provides no volatile/acquire/release ordering.
- `weakCompareAndSet(expected, update)`: volatile semantics.
- `weakCompareAndSetAcquire(expected, update)`: acquire semantics.
- `weakCompareAndSetRelease(expected, update)`: release semantics.

Because it can fail spuriously, weak CAS is normally used inside a loop:

~~~java
int observed = (int) VALUE.getAcquire();
while (!VALUE.weakCompareAndSetRelease(observed, observed + 1)) {
    observed = (int) VALUE.getAcquire();
}
~~~

In this example, each failure re-reads the value and retries the update. `getAcquire()` maintains ordering for the read; `weakCompareAndSetRelease()` publishes the update with release semantics. Unless specialized optimization is required, strong operations like `compareAndExchange()` are usually easier to read and reason about.

## 8. Choosing Acquire, Release, or Volatile?

Start from the data being transferred and the direction of the ordering relationship:

### Use acquire when

- The current thread needs to read state published by another thread.
- After observing the state, the thread will read additional related data.
- The algorithm only needs an acquire constraint on the consuming side.

### Use release when

- The current thread has prepared data and wants to publish the new state.
- Preceding writes must be kept before the update.
- The algorithm only needs a release constraint on the publishing side.

### Use volatile when

- Ordering is needed both before and after the operation.
- Clarity and correctness matter more than reducing memory ordering.
- There is no performance evidence showing one-way acquire/release is required.

Do not pick acquire/release simply because the name sounds lighter. A weaker mode placed on the wrong side can break the visibility protocol. Clearly identify which writer publishes, which reader observes, and which operations pair together.

## 9. Complete Runnable Example on Java 9

The example below illustrates two things:

1. `getAndAddAcquire()` and `getAndAddRelease()` both update a counter atomically and return the pre-update value.
2. The writer writes `payload` and then uses `getAndSetRelease(true)` to publish the state; the reader uses `getAcquire()` to observe the state before reading `payload`.

**File:** `VarHandleAcquireReleaseDemo.java`

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleAcquireReleaseDemo {
    private static int counter;
    private static int payload;
    private static boolean published;

    private static final VarHandle COUNTER;
    private static final VarHandle PAYLOAD;
    private static final VarHandle PUBLISHED;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            COUNTER = lookup.findStaticVarHandle(
                VarHandleAcquireReleaseDemo.class, "counter", int.class);
            PAYLOAD = lookup.findStaticVarHandle(
                VarHandleAcquireReleaseDemo.class, "payload", int.class);
            PUBLISHED = lookup.findStaticVarHandle(
                VarHandleAcquireReleaseDemo.class, "published", boolean.class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int beforeAcquire = (int) COUNTER.getAndAddAcquire(2);
        System.out.println("getAndAddAcquire previous: " + beforeAcquire);
        System.out.println("counter after acquire: " + (int) COUNTER.get());

        int beforeRelease = (int) COUNTER.getAndAddRelease(3);
        System.out.println("getAndAddRelease previous: " + beforeRelease);
        System.out.println("counter after release: " + (int) COUNTER.get());

        Thread reader = new Thread(() -> {
            while (!(boolean) PUBLISHED.getAcquire()) {
                Thread.onSpinWait();
            }
            int observed = (int) PAYLOAD.get();
            System.out.println("published payload: " + observed);
        });

        reader.start();
        PAYLOAD.set(42);
        PUBLISHED.getAndSetRelease(true);
        reader.join();
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 VarHandleAcquireReleaseDemo.java
java VarHandleAcquireReleaseDemo
~~~

Output:

~~~text
getAndAddAcquire previous: 0
counter after acquire: 2
getAndAddRelease previous: 2
counter after release: 5
published payload: 42
~~~

In the counter section, the old values are `0` and `2`, and the post-update values are `2` and `5`, respectively. The publication section uses one writer and one reader: the reader only reads `payload` after the acquire read observes the flag updated by the release update.

`Thread.onSpinWait()` is a hint for the wait loop and does not create synchronization itself. The ordering relationship in the example comes from `getAndSetRelease()` and `getAcquire()` on the same `published` flag.

## 10. Notes on Variable Types and Access Modes

`VarHandle` is a signature-polymorphic API. Argument types and return types must match the variable represented by the handle.

- Static field: create the handle with `findStaticVarHandle()`; do not pass a receiver when calling access modes.
- Instance field: create the handle with `findVarHandle()`; pass the object receiver as the first argument.
- `getAndAdd` requires a supported numeric variable type.
- Bitwise operations apply only to appropriate integer types.
- `compareAndExchange` and compare-and-set require `expected`/`update` compatible with the variable type.
- The `Lookup` must have access rights to the field; otherwise, creating the handle fails.

Checking support for a mode:

~~~java
boolean supported = handle.isAccessModeSupported(
    VarHandle.AccessMode.GET_AND_ADD_RELEASE
);
~~~

If a mode is unsupported for a specific handle, invoking the corresponding access mode may throw `UnsupportedOperationException`. Do not assume an operation is valid for every kind of field.

## 11. Common Pitfalls

| Mistake | Cause | Fix |
| --- | --- | --- |
| Thinking acquire/release loses atomicity | Confusing ordering with atomicity | Read-modify-write variants remain atomic; suffixes only change memory ordering |
| Using acquire on the writer side to publish | Acquire mainly protects accesses after the operation | Use release on the publishing side |
| Using release on the reader side to receive data | Release protects accesses before the operation | Use acquire on the consuming side |
| Thinking acquire and release equal volatile | Each mode only provides one direction of ordering | Use volatile when both directions are needed |
| Thinking `getAndAddAcquire()` provides release semantics | The acquire variant has no release ordering | Choose `getAndAddRelease()` or volatile when prior operations need publishing |
| Thinking `getAndAddRelease()` provides acquire semantics | The release variant has no acquire ordering | Choose acquire or volatile if subsequent accesses need ordering |
| Thinking `compareAndExchangeAcquire()` returns a boolean | The API returns a witness value | Compare witness with `expected` to know whether the exchange happened |
| Using weak CAS once and treating `false` as definite mismatch | Weak CAS can fail spuriously | Retry in a loop and re-read the value |
| Using read then set instead of RMW | Two separate operations can be interleaved by another thread | Use `getAndAdd`, compare-and-exchange, or an appropriate CAS |
| Using an access mode unsupported for the variable type | Not every mode applies to every handle | Check field type and `isAccessModeSupported()` |

## 12. Practical Rules

1. Clearly determine which atomicity and ordering the update operation needs.
2. Use an acquire variant on the consuming side when protecting accesses after the operation.
3. Use a release variant on the publishing side when protecting accesses before the operation.
4. Use the default volatile variant when both acquire and release semantics are needed.
5. Remember `getAndAddAcquire/Release()` are still atomic read-modify-write operations and return the old value.
6. Use `compareAndExchangeAcquire/Release()` when strong compare-and-exchange with one-way ordering is needed.
7. Use weak CAS inside a loop and handle the possibility of spurious failure.
8. Do not replace an atomic update with a `get()` then `set()` sequence under contention.
9. Do not infer ordering solely from a single run's result; reason under the Java Memory Model.
10. Check supported access modes and measure performance on realistic workloads.

## 13. Self-Check

- Which side's accesses does acquire ordering protect? Accesses after acquire cannot move before it.
- Which side's accesses does release ordering protect? Accesses before release cannot move after it.
- Is `getAndAddAcquire()` atomic? Yes, it is still an atomic read-modify-write operation.
- What value does `getAndAddRelease()` return? The value before the addition.
- When should the volatile variant be used? When both acquire and release ordering are needed.
- What does `compareAndExchangeRelease()` return? The witness value observed before deciding whether to update.
- Does Java 9 have `compareAndSetAcquire()`? No; strong compare-and-exchange provides the acquire/release variants.
- Can weak compare-and-set fail even when `expected` still matches? Yes, due to spurious failure.
- Why is weak CAS usually inside a loop? To retry on contention or spurious failure.
- Does `Thread.onSpinWait()` establish happens-before? No; it is only a hint for wait loops.

Core takeaway: **Acquire and release change the ordering of an update operation, while the atomicity of read-modify-write is preserved.** Use acquire on the receiving side, release on the publishing side, and volatile when both ordering directions are required.