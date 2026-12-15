# Wrapping Behavior with MethodHandles.tryFinally

The resulting handle has the same MethodType as target. Cleanup is always called after target finishes. If target succeeds, the failure parameter is null and result is the value returned by target. If target throws an exception, failure is that exception; the result parameter is set to the default value of the return type. For a void target, there is no result parameter.

## 1. Mechanism

`MethodHandles.tryFinally(target, cleanup)` is a method-handle combinator available since Java 9. It creates a new MethodHandle wrapping `target` with behavior equivalent to a `try-finally` block: invoking target, then always invoking cleanup to perform cleanup or record the outcome, regardless of whether target completes normally or throws an exception.

This combinator is useful when building dynamic MethodHandle pipelines where timing, audit logging, releasing auxiliary state, or recording errors must be attached to a handle without modifying the original method. It does not replace `try-with-resources` for ordinary resource management; use it when needing to compose behavior at the MethodHandle level.

```java
V target(A...);
V cleanup(Throwable failure, V result, A...);

V adapter(A... args) {
    V result = defaultValueOfV();
    Throwable failure = null;
    try {
        result = target(args);
    } catch (Throwable error) {
        failure = error;
        throw error;
    } finally {
        result = cleanup(failure, result, args);
    }
    return result;
}
```

This is pseudocode to understand the protocol. For a target returning `void`, cleanup does not accept a result parameter and also returns `void`.

## 2. Cleanup signature

| Target | Cleanup signature |
|---|---|
| `(A...)V`, V other than void | `(Throwable, V, A...)V` |
| `(A...)void` | `(Throwable, A...)void` |

Here `A...` is a prefix of the target parameter list. Cleanup may omit one or more trailing parameters of target, but the parameters it does accept must preserve the corresponding order and types.

A target `(String, int)int` can be paired with cleanup `(Throwable, int, String)int`. Cleanup receives the exception, the int result, and the first String parameter; it omits the last int parameter of target.

Rules:
1. The first parameter of cleanup must accept `Throwable`. Declare the exact type `Throwable`, rather than narrowing it to `Exception` or a specific exception.
2. If target does not return void, the second parameter of cleanup must match the return type of target.
3. Subsequent parameters of cleanup must match a prefix of target's parameters.
4. The return type of cleanup must be the same as the return type of target.
5. If signatures do not match, `MethodHandles.tryFinally` throws `IllegalArgumentException`; null arguments lead to `NullPointerException`.

Use `Throwable` for cleanup's first parameter because target can throw `RuntimeException`, `Error`, or another kind of Throwable. If cleanup only accepts `IOException`, an error not of that type may cause the adapter to throw `ClassCastException` before cleanup can process the original exception.

## 3. Success, failure, and cleanup

| Target outcome | Cleanup arguments | Handle outcome |
|---|---|---|
| Returns normally | failure = null; result = target value | Returns the value returned by cleanup |
| Throws exception; cleanup normal | failure = exception; result = default value of return type | Rethrows original exception |
| Throws exception; cleanup also throws exception | failure receives original exception; result is default value | Throws exception created by cleanup |

The value returned by cleanup becomes the result of the composed handle when target succeeds. If you want to preserve target's result, cleanup needs to return the result parameter. If cleanup returns a different value, it can transform the normal result of target.

When target has thrown an exception, cleanup returning normally does not turn the exception into a normal result. The original exception is still rethrown after cleanup completes. If cleanup throws a new exception, the new exception replaces the original exception; `tryFinally` does not automatically attach the original exception as suppressed like try-with-resources.

## 4. Runnable example

**Main.java**

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class Main {
    private static int parseAndMultiply(String input, int factor) {
        return Math.multiplyExact(Integer.parseInt(input), factor);
    }

    private static int fallback(NumberFormatException failure,
                                String input, int factor) {
        System.out.println("fallback input=" + input);
        return -1;
    }

    private static int cleanup(Throwable failure, int result, String input) {
        String status = failure == null
                ? "none" : failure.getClass().getSimpleName();
        System.out.println("cleanup input=" + input
                + ", failure=" + status
                + ", targetResult=" + result);
        return result;
    }

    private static int cleanupThrows(Throwable failure, int result, String input) {
        throw new IllegalStateException("cleanup failed");
    }

    private static void writeAudit(Throwable failure, String label) {
        String status = failure == null
                ? "none" : failure.getClass().getSimpleName();
        System.out.println("cleanup void target: " + label + ", failure=" + status);
    }

    private static void runTask(String label) {
        System.out.println("target void: " + label);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodHandle target = lookup.findStatic(
                Main.class, "parseAndMultiply",
                MethodType.methodType(int.class, String.class, int.class));
        MethodHandle cleanup = lookup.findStatic(
                Main.class, "cleanup",
                MethodType.methodType(
                        int.class, Throwable.class, int.class, String.class));
        MethodHandle guarded = MethodHandles.tryFinally(target, cleanup);

        int value = (int) guarded.invokeExact("21", 2);
        System.out.println("success result=" + value);

        try {
            int ignored = (int) guarded.invokeExact("oops", 2);
            throw new AssertionError("Expected NumberFormatException, got " + ignored);
        } catch (NumberFormatException expected) {
            System.out.println("propagated exception="
                    + expected.getClass().getSimpleName());
        }

        MethodHandle failingCleanup = lookup.findStatic(
                Main.class, "cleanupThrows",
                MethodType.methodType(
                        int.class, Throwable.class, int.class, String.class));
        MethodHandle guardedWithFailingCleanup =
                MethodHandles.tryFinally(target, failingCleanup);
        try {
            int ignored = (int) guardedWithFailingCleanup.invokeExact("oops", 2);
            throw new AssertionError("Expected cleanup failure, got " + ignored);
        } catch (IllegalStateException expected) {
            System.out.println("cleanup failure replaced target exception="
                    + expected.getClass().getSimpleName());
        }

        MethodHandle fallback = lookup.findStatic(
                Main.class, "fallback",
                MethodType.methodType(int.class,
                        NumberFormatException.class, String.class, int.class));
        MethodHandle caught = MethodHandles.catchException(
                target, NumberFormatException.class, fallback);
        MethodHandle converted = MethodHandles.tryFinally(caught, cleanup);
        int fallbackValue = (int) converted.invokeExact("oops", 2);
        System.out.println("converted result=" + fallbackValue);

        MethodHandle voidTarget = lookup.findStatic(
                Main.class, "runTask",
                MethodType.methodType(void.class, String.class));
        MethodHandle voidCleanup = lookup.findStatic(
                Main.class, "writeAudit",
                MethodType.methodType(void.class, Throwable.class, String.class));
        MethodHandle guardedVoid = MethodHandles.tryFinally(voidTarget, voidCleanup);
        guardedVoid.invokeExact("refresh");
    }
}
```

Commands:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Output:

```text
cleanup input=21, failure=none, targetResult=42
success result=42
cleanup input=oops, failure=NumberFormatException, targetResult=0
propagated exception=NumberFormatException
cleanup failure replaced target exception=IllegalStateException
fallback input=oops
cleanup input=oops, failure=none, targetResult=-1
converted result=-1
target void: refresh
cleanup void target: refresh, failure=none
```

In the example, target has MethodType `(String, int)int`. Cleanup has type `(Throwable, int, String)int` so it receives target's String prefix and omits the factor argument. When target throws an error, cleanup's result argument is 0 because the return type is int.

## 5. Void target

If target returns `void`, cleanup has no result parameter. The signature is `(Throwable, A...)void`:

```java
private static void runTask(String label) { }

private static void writeAudit(Throwable failure, String label) {
    // Record completion status.
}

MethodHandle voidTarget = lookup.findStatic(
        Main.class, "runTask",
        MethodType.methodType(void.class, String.class));
MethodHandle voidCleanup = lookup.findStatic(
        Main.class, "writeAudit",
        MethodType.methodType(void.class, Throwable.class, String.class));

MethodHandle guardedVoid = MethodHandles.tryFinally(voidTarget, voidCleanup);
guardedVoid.invokeExact("refresh");
```

Both handles must return void. Cleanup receives only the exception and the selected leading parameters from target.

## 6. Cleanup throws an exception

If target throws `NumberFormatException` but cleanup throws `IllegalStateException`, the caller receives `IllegalStateException`. This is the same behavior as an exception thrown inside a regular finally block masking the exception being propagated out.

Therefore cleanup should be short, controlled, and avoid throwing unnecessary errors. If cleanup performs logging, closes auxiliary state, or releases resources, clearly decide how to handle cleanup errors so they do not mask the primary cause.

## 7. Converting an exception to a fallback

`tryFinally` does not catch and convert an exception into a normal result. If you want to turn a specific exception into a fallback result, use `catchException` to handle the exception first, and then wrap that handle with `tryFinally`.

```java
MethodHandle fallback = lookup.findStatic(
        Main.class, "fallback",
        MethodType.methodType(
                int.class, NumberFormatException.class, String.class, int.class));

MethodHandle caught = MethodHandles.catchException(
        target, NumberFormatException.class, fallback);

MethodHandle guarded = MethodHandles.tryFinally(caught, cleanup);
int value = (int) guarded.invokeExact("oops", 2);
```

`catchException` catches `NumberFormatException` and invokes fallback returning -1. From the perspective of `tryFinally`, the `caught` handle completed normally with result -1, so cleanup receives `failure = null` and `result = -1`. Exceptions of other types not handled by the handler still propagate outward and are observed by cleanup.

## 8. Combinator composition order

- `tryFinally(target, cleanup)`: cleanup sees the exception thrown by target.
- `tryFinally(catchException(target, E.class, handler), cleanup)`: if target throws E and handler returns normally, cleanup sees handler's result and failure = null.
- If handler throws a new exception, cleanup sees that new exception.
- If cleanup throws an exception, cleanup's error may replace the error being propagated by target or handler.

Design the composition order according to business requirements: whether to record the original exception or transform it first. Explicitly state the MethodType of each handle and test both the success path and the error path.

## 9. Common mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Cleanup does not accept Throwable first | Wrong parameter structure | Add a first parameter of type Throwable |
| Cleanup uses Exception instead of Throwable | Might fail to receive Error or other Throwable | Prefer Throwable |
| Forgetting the result parameter | Target has non-void return type | Add a second parameter matching the return type |
| Adding result for a void target | Void has no result value | Accept only Throwable followed by the arguments |
| Cleanup returns the wrong type | Target and cleanup return types do not match | Use the same return type |
| Cleanup accepts wrong target arguments | Remaining arguments are not a matching-type prefix | Keep exact order and types; only omit trailing arguments |
| Expecting cleanup to swallow exceptions | tryFinally does not convert exceptions into normal returns | Use catchException first if a fallback is needed |
| Cleanup throws unintentional errors | Cleanup error replaces target error | Handle cleanup errors intentionally |
| Assuming cleanup always receives a real result | Target threw an exception | For primitive/reference types, cleanup receives the default value as a placeholder |

## 10. When should tryFinally be used?

Use `MethodHandles.tryFinally` when needing to attach a cleanup or observation operation to a dynamic MethodHandle, such as recording execution time, auditing success/failure, restoring auxiliary state, or building framework adapters that transform a MethodHandle without modifying the original method.

If simply invoking a normal method and managing resources, standard `try-finally` or `try-with-resources` syntax is usually easier to read. `tryFinally` shines when behavior needs to be represented, composed, and passed along as a MethodHandle.

`MethodHandles.tryFinally` is a Java 9 combinator used to wrap a target handle with a cleanup handle. Cleanup is always called and receives the exception along with the target result (if any); the original exception is still propagated if cleanup finishes normally. To convert an exception into a fallback result, use `catchException` before `tryFinally`. The cleanup signature must exactly match the return type, Throwable, and an argument prefix of target.