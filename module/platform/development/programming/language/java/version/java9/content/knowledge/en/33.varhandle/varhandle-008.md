# getAndSet, getAndAdd, and Bitwise Updates with VarHandle

## Objectives

After this lesson, you will be able to:

- Use the `getAndSet`, `getAndAdd`, and `getAndBitwiseOr/And/Xor` access modes to atomically update a variable.
- Understand that these methods return the value before the update.
- Choose OR, AND, or XOR to set, clear, and toggle bits in a status flag.
- Distinguish an atomic read-modify-write operation from a normal read-then-write sequence.
- Choose default, Acquire, or Release memory ordering according to the synchronization protocol.
- Create properly typed VarHandles and handle unsupported access modes.

## 1. VarHandle and atomic read-modify-write

`VarHandle` is a strongly typed reference to a variable or a family of variables. It can represent an instance field, static field, array element, and certain memory regions supported by the API.

Java 9 introduced VarHandle into the JDK to provide read, write, and atomic update operations with multiple levels of memory ordering. In this lesson, we focus on read-modify-write operations:

- Read the current value.
- Compute a new value from the current value and an argument.
- Write the new value as a single atomic operation.
- Return the old value read within that same operation.

This is a read-modify-write (RMW) operation. Two threads calling RMW concurrently on the same variable will not overwrite each other's updates like separate `get()` and `set()` calls would.

Unsafe example under multiple threads:

~~~java
int old = (int) COUNT.getVolatile(state);
COUNT.setVolatile(state, old + 1);
~~~

Two threads may read the same value and write back identical results, losing an increment. Use `getAndAdd` to combine the read, addition, and write into one atomic operation:

~~~java
int old = (int) COUNT.getAndAdd(state, 1);
~~~

Each call updates the variable exactly once. The returned value is the value prior to the update, not the new value.

## 2. getAndSet: replacing a value and receiving the old value

`getAndSet` sets the variable to a new value and returns the old value:

~~~java
String previous = (String) STATUS.getAndSet(state, "READY");
~~~

If `STATUS` currently holds `"NEW"`, after the call:

- The returned value is `"NEW"`.
- The current value of the field is `"READY"`.

This method is useful for state transitions, replacing references, or retrieving the previous value while installing a new one.

For reference fields, the operation only replaces the reference atomically. It does not make the referenced object thread-safe and does not synchronize the fields inside that object.

Example using `getAndSet` to claim ownership of a boolean flag:

~~~java
boolean wasRunning = (boolean) RUNNING.getAndSet(state, true);
if (!wasRunning) {
    startWorker();
}
~~~

Updating the flag is atomic. However, if multiple threads need to coordinate both toggling the flag and launching another resource, design clearly who is responsible for starting and handling errors after claiming ownership.

## 3. getAndAdd: atomic addition

`getAndAdd` adds a value to the variable and returns the value before addition:

~~~java
int previous = (int) COUNT.getAndAdd(state, 5);
~~~

If `COUNT` starts at `10`, after the call:

- `previous` equals `10`.
- `COUNT` equals `15`.

This access mode is suitable for counters, sequence numbers, work counts, or accumulators updated by multiple threads.

VarHandle supports numeric atomic updates for primitive integral and floating-point types permitted by the handle, including `byte`, `short`, `char`, `int`, `long`, `float`, and `double`. Do not apply `getAndAdd` to reference fields or `boolean`.

For types with a finite range, consider overflow. For example, addition on `int` does not automatically throw an exception when exceeding `Integer.MAX_VALUE`; the result follows Java integer arithmetic and can wrap around.

For `float` and `double`, the update remains atomic, though arithmetic results remain subject to floating-point precision rules. Do not assume floating-point addition is associative like integers.

## 4. getAndBitwiseOr, getAndBitwiseAnd, and getAndBitwiseXor

Three bitwise access modes update the current value using a mask. Each method returns the value prior to the update.

| Method | Formula | Common usage |
|---|---|---|
| `getAndBitwiseOr(mask)` | `old \| mask` | Set bits |
| `getAndBitwiseAnd(mask)` | `old & mask` | Keep a set of bits, clear remaining bits |
| `getAndBitwiseXor(mask)` | `old ^ mask` | Toggle selected bits |

Suppose a `flags` field stores read and write permissions:

~~~java
static final int READ = 1;   // 0001
static final int WRITE = 2;  // 0010
~~~

### 4.1. OR to turn bits on

~~~java
int previous = (int) FLAGS.getAndBitwiseOr(state, READ | WRITE);
~~~

ORing with a mask sets the corresponding bits to 1 and leaves other bits unchanged. If the flags start at 0, the new value is 3.

### 4.2. AND to clear bits

To clear only the `READ` bit, use the bitwise complement mask of `READ`:

~~~java
int previous = (int) FLAGS.getAndBitwiseAnd(state, ~READ);
~~~

ANDing with `~READ` sets the `READ` bit to 0 while preserving all other bits. If the flags were `READ | WRITE`, the new result retains only `WRITE`.

Distinguish this from `getAndBitwiseAnd(state, READ)`: the `READ` mask keeps only the `READ` bit and clears every other bit.

### 4.3. XOR to toggle bits

~~~java
int previous = (int) FLAGS.getAndBitwiseXor(state, WRITE);
~~~

XORing with a mask flips the state of bits that are 1 in the mask. A bit that was 0 becomes 1; a bit that was 1 becomes 0. Use XOR when the operation genuinely means toggle, not to force a bit to a fixed state.

These bitwise operations also have access mode forms for `boolean` fields. When the variable type is `boolean`, OR, AND, and XOR operate as their corresponding logical operations.

## 5. The return value is always the pre-update value

Methods named `getAnd...` return the old value:

~~~java
int old = (int) COUNT.getAndAdd(state, 2);
~~~

If the initial value is `7`, `old` is `7` and the new value is `9`.

If you need the new value produced by that specific update, for addition you can compute `old + delta`, and for bitwise operations you can compute `old | mask`, `old & mask`, or `old ^ mask`. However, another thread could still update the variable right after your operation. Therefore, a separate subsequent read might observe an even newer value.

Do not write:

~~~java
COUNT.getAndAdd(state, 1);
int newValue = (int) COUNT.getVolatile(state);
~~~

and assume `newValue` is guaranteed to be the exact result of the call you just made. It is the current value at the time the second read executes.

If you need an atomic decision conditioned on the current value, consider `compareAndSet` or `compareAndExchange` with a properly designed CAS loop. `getAnd...` operations fit when the update is determined directly by the operand.

## 6. Creating a VarHandle for the right variable

For an instance field, use `MethodHandles.Lookup.findVarHandle`:

~~~java
VarHandle countHandle = MethodHandles.lookup().findVarHandle(
        State.class, "count", int.class);
~~~

When calling an access mode, pass the object owning the field before the update arguments:

~~~java
int old = (int) countHandle.getAndAdd(state, 1);
~~~

For a static field, use `findStaticVarHandle`; do not pass a receiver object:

~~~java
VarHandle totalHandle = MethodHandles.lookup().findStaticVarHandle(
        State.class, "total", long.class);

long oldTotal = (long) totalHandle.getAndAdd(1L);
~~~

For array elements, use the factory method:

~~~java
VarHandle elements =
        MethodHandles.arrayElementVarHandle(int[].class);

int[] values = new int[4];
int oldElement = (int) elements.getAndAdd(values, 2, 10);
~~~

A VarHandle has a variable type and coordinate types. The count, order, and types of arguments must match the handle. Because access mode methods are signature-polymorphic, use exact argument types and result casts:

~~~java
int old = (int) countHandle.getAndAdd(state, 1);
String previous = (String) statusHandle.getAndSet(state, "READY");
~~~

## 7. Memory ordering: default, Acquire, and Release

Atomic update access modes come in several memory ordering variants.

| Group | Examples | Primary meaning |
|---|---|---|
| Default | `getAndSet`, `getAndAdd`, `getAndBitwiseOr` | Volatile-like memory effects for both read and write |
| Acquire | `getAndSetAcquire`, `getAndAddAcquire` | Read has acquire; write has plain semantics |
| Release | `getAndSetRelease`, `getAndAddRelease` | Read has plain semantics; write has release |

`Acquire` and `Release` variants also exist for bitwise update operations.

Use the default form first if you need volatile behavior and do not yet have a specific memory ordering protocol. The default form performs an atomic update with volatile-style memory effects.

Acquire and Release allow building lighter-weight synchronization protocols:

- Acquire ensures subsequent reads/writes are not reordered before the acquire operation and can observe data published by a corresponding release.
- Release ensures prior reads/writes are not reordered after the release operation.

These variants still perform atomic updates. The difference lies in cross-variable ordering and visibility relationships. Use them only when you understand the happens-before relationships your program needs; do not switch to Acquire/Release merely assuming they are always faster.

A common point of confusion: memory ordering is determined by the VarHandle access mode. The `volatile` modifier on the field declaration does not change the semantics of the invoked access mode. Mixing plain `get` with `getVolatile`, or mixing access modes with different orderings on the same variable, must be carefully designed.

## 8. Complete example: updating status, counter, and bit flags

Create the file **VarHandleAtomicUpdatesDemo.java**:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class VarHandleAtomicUpdatesDemo {

    private static final int READ = 1;
    private static final int WRITE = 2;

    private static final class State {
        volatile String status = "NEW";
        volatile int count;
        volatile int flags;
    }

    private static final VarHandle STATUS;
    private static final VarHandle COUNT;
    private static final VarHandle FLAGS;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            STATUS = lookup.findVarHandle(
                    State.class, "status", String.class);
            COUNT = lookup.findVarHandle(
                    State.class, "count", int.class);
            FLAGS = lookup.findVarHandle(
                    State.class, "flags", int.class);
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    public static void main(String[] args) throws Exception {
        State state = new State();

        String oldStatus =
                (String) STATUS.getAndSet(state, "READY");
        System.out.println("status previous = " + oldStatus);
        System.out.println("status current = "
                + STATUS.getVolatile(state));

        int oldCount = (int) COUNT.getAndAdd(state, 5);
        System.out.println("count previous = " + oldCount);
        System.out.println("count current = " + COUNT.getVolatile(state));

        int beforeOr =
                (int) FLAGS.getAndBitwiseOr(state, READ | WRITE);
        System.out.println("flags before OR = " + beforeOr);
        System.out.println("flags after OR = " + FLAGS.getVolatile(state));

        int beforeXor =
                (int) FLAGS.getAndBitwiseXor(state, WRITE);
        System.out.println("flags before XOR = " + beforeXor);
        System.out.println("flags after XOR = " + FLAGS.getVolatile(state));

        int beforeAnd =
                (int) FLAGS.getAndBitwiseAnd(state, ~READ);
        System.out.println("flags before AND = " + beforeAnd);
        System.out.println("flags after AND = " + FLAGS.getVolatile(state));

        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            List<Future<?>> tasks = new ArrayList<>();

            for (int worker = 0; worker < 4; worker++) {
                tasks.add(executor.submit(() -> {
                    for (int index = 0; index < 1000; index++) {
                        COUNT.getAndAdd(state, 1);
                    }
                }));
            }

            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        System.out.println("count after concurrent adds = "
                + COUNT.getVolatile(state));
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out VarHandleAtomicUpdatesDemo.java
java -cp out VarHandleAtomicUpdatesDemo
~~~

Exact output:

~~~text
status previous = NEW
status current = READY
count previous = 0
count current = 5
flags before OR = 0
flags after OR = 3
flags before XOR = 3
flags after XOR = 1
flags before AND = 1
flags after AND = 0
count after concurrent adds = 4005
~~~

Four workers each perform 1,000 additions on one field. The counter starts at 5 and ends at 4,005. Each addition uses an atomic `getAndAdd`, so no increments are lost from two threads reading and overwriting each other's results.

The example also demonstrates `getAndSet` replacing the status, OR setting two bits, XOR flipping the `WRITE` bit, and AND with `~READ` clearing the `READ` bit.

## 9. Checking access modes and handling errors

Not every VarHandle supports every access mode. For instance, a handle pointing to a read-only field such as `final` does not support write or atomic update operations.

You can check beforehand:

~~~java
if (!COUNT.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD)) {
    throw new UnsupportedOperationException("GET_AND_ADD is unavailable");
}
~~~

Common errors:

| Error | Common cause |
|---|---|
| `UnsupportedOperationException` | Handle does not support the access mode, e.g., read-only variable |
| `WrongMethodTypeException` | Types or count of arguments at the call site do not match the handle's type |
| `ClassCastException` | Reference value is incompatible with the variable type |
| `NullPointerException` | Required receiver or coordinate argument is null |
| `NoSuchFieldException` | Field name or field type at lookup is incorrect |
| `IllegalAccessException` | Lookup lacks permission to access the field |

When creating a handle for a private field, access permissions are checked at VarHandle creation time. The handle then acts as a capability to access that variable; do not share sensitive handles with untrusted code.

## 10. Limitations of atomic operations

Atomicity applies to a single variable referenced by the VarHandle and a single access mode invocation. It does not automatically create a transaction across multiple fields.

For example, if you need to simultaneously update `balance` and `version` so an invariant always holds, two separate `getAndAdd` calls do not make the pair of changes atomic as a whole. Use a lock, an immutable state replaced via CAS, or an appropriate synchronization protocol.

Additionally:

- `getAndSet` does not protect mutable contents of the assigned object.
- `getAndAdd` does not prevent numeric type overflow.
- `getAndBitwiseXor` is a toggle operation; toggling twice with the same mask returns bits to their initial state.
- The returned value is the old snapshot of that operation itself, not a value guaranteed to still be current after the method returns if other threads continue updating.
- Do not use a plain read to observe data published via another volatile/acquire-release protocol.

## 11. Common mistakes

### Splitting get and set when an atomic update is needed

A separate read/write pair can lose updates under multi-thread contention. Use the right `getAnd...` access mode.

### Thinking the method returns the new value

`getAndSet`, `getAndAdd`, and `getAndBitwise...` return the pre-update value. If you need the new value, compute it from the old value or design an appropriate API.

### Using AND with the wrong mask to clear a bit

To clear a bit, use a mask with that bit set to 0, typically `~FLAG`. ANDing directly with `FLAG` clears all bits not in `FLAG`.

### Using XOR to set a fixed bit

XOR flips the bit. If the bit might already be 1, XOR will turn it off. Use OR to guarantee setting a bit; use AND with the appropriate mask to clear it.

### Confusing an atomic operation on one field with a transaction

Multiple access modes do not automatically synchronize a group of fields. Use a lock or a CAS protocol if an invariant spans multiple variables.

### Choosing Acquire/Release without establishing happens-before

Acquire/Release has different ordering from the default volatile form. Choose them only when the data publication and consumption protocol is well defined.

### Assuming the volatile modifier governs all VarHandle accesses

The invoked access mode determines memory effects. Mixing different access modes on the same variable requires analysis under the Java Memory Model.

### Passing wrong argument types

VarHandle access modes have specific call-site types. Use exact primitives, receiver, and return types; inspect `accessModeType` when diagnosing.

## 12. Checklist

- [ ] Selected the right field or array element and created a properly typed VarHandle.
- [ ] Used `getAndSet` when replacing a value and retrieving the old value.
- [ ] Used `getAndAdd` for atomic addition.
- [ ] Used OR to set bits, AND with the right mask to clear bits, and XOR to flip bits.
- [ ] Remembered that `getAnd...` methods return the pre-update value.
- [ ] Accounted for overflow and arithmetic precision.
- [ ] Selected appropriate memory ordering; defaulted to volatile when there is no reason to use Acquire/Release.
- [ ] Checked whether the access mode is supported when compatibility is required.
- [ ] Avoided relying on a single atomic operation to protect invariants spanning multiple fields.
- [ ] Compiled and ran the example on Java 9+.

## 13. References

- [Java SE 17 API: VarHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Java SE 17 API: MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)