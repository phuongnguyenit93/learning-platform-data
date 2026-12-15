# Creating Lazy Fallback Values with `Objects.requireNonNullElseGet()`

`Objects.requireNonNullElseGet()` provides a default value when a reference is `null`. The key point of this method is that the fallback value is produced through a `Supplier`, so the supplier is only invoked when the primary argument is actually `null`. If the primary argument already has a value, the program receives that value back and does not need to compute the fallback.

This method was added in Java 9 and remains a current API. It is useful when creating the fallback value is expensive, requires reading configuration, calls a factory, or has side effects that should only occur when data is missing. If the fallback is simple and already available, `Objects.requireNonNullElse()` may be easier to read.

## 1. Signature and Execution Flow

Generic signature:

```java
public static <T> T requireNonNullElseGet(
        T obj,
        Supplier<? extends T> supplier
);
```

- `obj`: the input value to check.
- `supplier`: the object that provides the fallback value if `obj` is `null`.
- Result: `obj` if it is non-null; otherwise, the result produced by `supplier.get()`.

The execution flow can be understood as follows:

```text
Is obj non-null?
  ├─ Yes -> return obj; do not call supplier
  └─ No  -> call supplier.get()
                ├─ result is non-null -> return result
                └─ result is null     -> throw NullPointerException
```

Evaluation of the fallback is deferred until needed. This is what gives meaning to the word `Get` in the method name: the method accepts a supplier to fetch the value later, rather than accepting a precomputed fallback value.

## 2. Basic Example

```java
import java.util.Objects;

String configuredName = null;
String name = Objects.requireNonNullElseGet(
        configuredName,
        () -> "Guest"
);

System.out.println(name);
```

Because `configuredName` is `null`, the supplier is called and produces the string `Guest`. Output:

```text
Guest
```

If `configuredName` is `Linh`, the method returns `Linh` and the supplier is not called.

## 3. Proving the Supplier Only Runs When Needed

To clearly see the lazy behavior, you can count how many times the supplier is invoked:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class RequireNonNullElseGetDemo {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();
        Supplier<String> fallback = () -> {
            calls.incrementAndGet();
            return "generated";
        };

        String existing = Objects.requireNonNullElseGet("provided", fallback);
        System.out.println("Existing: " + existing);
        System.out.println("Supplier calls: " + calls.get());

        String generated = Objects.requireNonNullElseGet(null, fallback);
        System.out.println("Fallback: " + generated);
        System.out.println("Supplier calls: " + calls.get());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 RequireNonNullElseGetDemo.java
java RequireNonNullElseGetDemo
```

Stdout output:

```text
Existing: provided
Supplier calls: 0
Fallback: generated
Supplier calls: 1
```

In the first call, `obj` is `provided`, so the supplier does not run and the counter stays `0`. The second call passes `null`, so the supplier runs exactly once and returns `generated`.

## 4. Why Use a Supplier Instead of a Direct Default Value?

`Objects.requireNonNullElse()` takes a precomputed default value:

```java
String name = Objects.requireNonNullElse(
        configuredName,
        createDefaultName()
);
```

Java evaluates the arguments of a method call before invoking the method. Therefore, `createDefaultName()` still runs even when `configuredName` is non-null. This is eager evaluation.

By contrast, `requireNonNullElseGet()` accepts a lambda or method reference:

```java
String name = Objects.requireNonNullElseGet(
        configuredName,
        this::createDefaultName
);
```

The method reference only describes the action of creating the fallback. The `createDefaultName()` method is only called when `configuredName` is `null`. This is lazy evaluation.

Choose `requireNonNullElseGet()` when creating the fallback consumes resources, needs to read external data, or should only execute in the missing-value case. If the default value is a constant or a very cheap expression, `requireNonNullElse()` is usually simpler and more readable.

## 5. Null Conditions and Exceptions

The method guarantees that the returned result is not `null`. Therefore:

- If `obj` is non-null, the method returns `obj`; the supplier is not called.
- If `obj` is `null` but `supplier` is `null`, the method throws `NullPointerException`.
- If `obj` is `null` and `supplier.get()` returns `null`, the method throws `NullPointerException`.
- If `supplier.get()` throws an unchecked exception, that exception propagates to the caller; the method does not automatically turn it into another default value.

Example of a fallback returning `null` being invalid:

```java
String value = Objects.requireNonNullElseGet(
        null,
        () -> null
); // throws NullPointerException
```

If the input argument is already non-null, the supplier does not need to be dereferenced. Even so, in application code, pass a valid supplier rather than intentionally passing `null`; doing so keeps the call clear and prevents errors when input state changes.

The supplier is called synchronously on the thread calling `requireNonNullElseGet()`. The method does not spawn a thread, does not run asynchronously, and does not cache the result. If called multiple times with `obj == null`, the supplier will be called once per invocation; if caching is needed, manage the cache in a component with clear responsibility.

## 6. Comparison with `requireNonNullElse()` and Optional

| API | Fallback value | When is the fallback computed? |
| --- | --- | --- |
| `Objects.requireNonNullElse(obj, defaultObj)` | An existing value | Expression creating `defaultObj` is evaluated before the call |
| `Objects.requireNonNullElseGet(obj, supplier)` | A `Supplier` | Supplier is called only when `obj` is `null` |
| `optional.orElse(other)` | An existing value | Expression creating `other` is evaluated before the call |
| `optional.orElseGet(supplier)` | A `Supplier` | Supplier is called only when the Optional is empty |

`Objects.requireNonNullElseGet()` works directly with a nullable reference. `Optional.orElseGet()` works with an existing `Optional<T>` and uses the supplier when the Optional is empty. The two APIs share a similar lazy fallback idea, but have different inputs and contracts.

Example with Optional:

```java
Optional<String> optionalName = Optional.empty();
String name = optionalName.orElseGet(() -> "Guest");
```

If the data is already modeled with `Optional`, continue using the Optional API. If you are receiving a nullable reference and simply want to select a non-null fallback value, `Objects.requireNonNullElseGet()` is the direct choice.

## 7. When Should You Use It?

**Suitable when:**

- The input value can be `null` and the fallback only needs to be created when the input is missing.
- The fallback is costly, such as constructing an object, reading a configuration file, or calling a factory.
- You want to use a method reference to separate default value creation logic into a named method.
- The program contract requires the resulting value to always be non-null.

**Should not be used when:**

- The input value cannot be `null` by contract; in that case no fallback is needed.
- The supplier can return `null`; the method will throw `NullPointerException`, so the value creation logic needs to be fixed.
- You want to represent absence as part of the API; consider `Optional<T>` instead of passing `null` throughout.
- You need to handle multiple business branches or need a potentially absent result; an `if` statement or an Optional processing chain may be more appropriate.

## 8. Common Mistakes

- **Confusing `ElseGet` with `Else`:** passing `createDefault()` to `requireNonNullElseGet` will fail to type-check because the second parameter expects a `Supplier`, not a value `T`. Use `() -> createDefault()` or `this::createDefault`.
- **Thinking the fallback always runs:** the supplier is only called when the first argument is `null`.
- **Supplier returning `null`:** the method throws `NullPointerException`; make sure the fallback produces a valid value.
- **Assuming the method catches exceptions:** exceptions from the supplier propagate outward; handle them in the supplier or at the call site.
- **Using a supplier for a simple constant:** a lambda adds no meaningful benefit if the fallback is cheap and already available; `requireNonNullElse()` is easier to read.
- **Confusing with Optional:** `requireNonNullElseGet()` takes a nullable reference, whereas `Optional.orElseGet()` takes an Optional.

`Objects.requireNonNullElseGet()` is a way to create a non-null fallback on demand. Use it when the input can be null and the cost of creating the fallback value should only be incurred in that branch; choose `requireNonNullElse()` when a default value is already available and eager evaluation is appropriate.