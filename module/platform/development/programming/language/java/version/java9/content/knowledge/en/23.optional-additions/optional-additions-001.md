# Handling Both Branches with `Optional.ifPresentOrElse()`

`Optional.ifPresentOrElse()` allows handling both cases of an `Optional`: when a value is present and when no value is present. When a value is present, the method invokes a `Consumer` with that value; when empty, it runs a separate `Runnable`. As a result, both branches of the same decision are placed side by side, making the code easy to read and less likely to miss the empty branch.

This method was added in Java 9 and remains a current API. It is suitable when each branch needs to perform an action. If the goal is to produce a resulting value, transformation methods such as `map()`, `flatMap()`, `orElse()`, or `orElseGet()` are usually more appropriate.

## 1. Signature and How It Works

The signature of the method is:

```java
void ifPresentOrElse(Consumer<? super T> action, Runnable emptyAction)
```

The two parameters have different responsibilities:

| Parameter | Type | When invoked |
| --- | --- | --- |
| `action` | `Consumer<? super T>` | When the `Optional` has a value; receives that value as an argument |
| `emptyAction` | `Runnable` | When the `Optional` is empty; receives no arguments |

The method has a `void` return type. It does not return a value from a callback and does not transform the `Optional` into a new result. In a single call, only the callback corresponding to the current state is executed.

Short example:

```java
Optional<String> name = Optional.of("Linh");

name.ifPresentOrElse(
        value -> System.out.println("Welcome, " + value + "!"),
        () -> System.out.println("No name was provided.")
);
```

Because `name` holds the value `Linh`, the first lambda is invoked with `value` equal to `Linh`. The second lambda does not run.

## 2. Handling Both Present and Empty Cases

In practice, a lookup method may return an `Optional<T>` to represent that a result may or may not exist. The caller can place both corresponding actions directly at the call site:

```java
Optional<User> user = userRepository.findById(userId);

user.ifPresentOrElse(
        this::showUser,
        () -> showNotFound(userId)
);
```

If the user is found, `showUser` receives that object. If not found, `showNotFound` is called with the user ID being looked up. Both branches are expressed explicitly, instead of having to combine `isPresent()` with a `get()` call.

You should not call `get()` in the empty branch. When `Optional` is empty, `get()` throws `NoSuchElementException`; `ifPresentOrElse()` already provides a dedicated callback to handle this situation.

## 3. Complete Java Example

The following example demonstrates three cases: an `Optional` with a value, an `Optional.empty()`, and a `null` value converted into an empty `Optional` using `ofNullable()`.

Create the file `IfPresentOrElseDemo.java`:

```java
import java.util.Optional;

public class IfPresentOrElseDemo {
    private static void report(Optional<String> maybeName) {
        maybeName.ifPresentOrElse(
                name -> System.out.println("Welcome, " + name + "!"),
                () -> System.out.println("No name was provided.")
        );
    }

    public static void main(String[] args) {
        report(Optional.of("Linh"));
        report(Optional.empty());
        report(Optional.ofNullable(null));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 IfPresentOrElseDemo.java
java IfPresentOrElseDemo
```

Stdout output:

```text
Welcome, Linh!
No name was provided.
No name was provided.
```

`Optional.of("Linh")` creates an `Optional` with a value. `Optional.empty()` creates an empty `Optional`. `Optional.ofNullable(null)` also creates an empty `Optional` because the input is `null`; therefore, both of the latter cases run `emptyAction`.

`Optional.of(null)` behaves differently: it throws `NullPointerException` immediately when creating the `Optional`. Use `ofNullable()` when the input may be `null` and you want to represent that case as `Optional.empty()`.

## 4. Callback Types and Method References

The first parameter is `Consumer<? super T>`, so the callback accepts one argument compatible with the type of value held inside the `Optional`. The second parameter is `Runnable`, because the empty branch has no value to pass in.

You can use lambdas:

```java
optional.ifPresentOrElse(
        value -> process(value),
        () -> handleMissingValue()
);
```

Or use method references when suitable methods already exist:

```java
optional.ifPresentOrElse(
        this::process,
        this::handleMissingValue
);
```

The `process` method must accept one parameter compatible with the element type; `handleMissingValue` must be a zero-parameter method returning `void`. If the empty branch needs additional information outside the `Optional`, the lambda can capture that variable, such as `userId` in the user lookup example.

## 5. What Happens If a Callback Is Invalid or Throws an Exception?

Both callbacks must be provided appropriately for the branches they handle. If the `Optional` has a value but `action` is `null`, the call throws `NullPointerException`. If the `Optional` is empty but `emptyAction` is `null`, the call also throws `NullPointerException`. Pass valid lambdas or method references for both branches.

If the invoked callback throws an unchecked exception, that exception propagates out of the `ifPresentOrElse()` call; the method does not catch errors automatically and does not run the other branch. For example, if `action` throws an exception, `emptyAction` is not executed as a fallback mechanism.

The callbacks of `ifPresentOrElse()` execute immediately on the thread calling the method. This API does not create threads, does not run asynchronously, and does not perform automatic retries. If a callback performs I/O or updates an external system, you must design appropriate error handling and side-effect management yourself.

## 6. Comparison with Related Optional Methods

| Method | Purpose |
| --- | --- |
| `ifPresent(action)` | Performs an action only when a value is present; does nothing when empty |
| `ifPresentOrElse(action, emptyAction)` | Performs one of two actions depending on the state |
| `map(mapper)` | Transforms a present value into another value while keeping the result as an `Optional` |
| `flatMap(mapper)` | Transforms into another `Optional` without nesting `Optional<Optional<T>>` |
| `orElse(other)` | Returns the present value or uses a fallback value |
| `orElseGet(supplier)` | Returns the present value or invokes a supplier to produce a fallback value when empty |
| `orElseThrow(supplier)` | Returns the present value or throws an exception when empty |

For example, if you only need to build a string message, you can use a transformation and a default value:

```java
String message = optionalName
        .map(name -> "Welcome, " + name + "!")
        .orElse("No name was provided.");
```

This code produces a `String` for further use. In contrast, `ifPresentOrElse()` is suitable when each branch performs an action such as displaying information, recording status, or invoking a processing method.

`orElse()` evaluates its argument before the method call occurs, even when the `Optional` already holds a value. `orElseGet()` invokes the supplier only when the `Optional` is empty. If creating the fallback value is expensive or has side effects, consider `orElseGet()`.

## 7. Common Mistakes

- **Swapping the order of the two callbacks:** the first parameter is always for the present branch; the second parameter is for the empty branch.
- **Mistakenly writing `Runnable` as a lambda with a parameter:** `emptyAction` takes no value. Use `() -> ...`, not `value -> ...`.
- **Calling `get()` in the empty branch:** this branch runs only when no value is present, so `get()` will fail.
- **Passing `null` instead of a callback:** the callback for the branch being executed must be valid; pass an empty lambda `() -> {}` if no action is actually needed in that branch.
- **Expecting the method to return a result:** `ifPresentOrElse()` returns `void`. Use `map`, `flatMap`, `orElse`, or `orElseGet` if you need a value.
- **Assuming the method catches exceptions:** errors thrown by a callback propagate outward. If error handling is needed, handle it inside the callback or at the call site.
- **Calling on a null `Optional` reference:** the `Optional` itself must be a valid object. If a source may return a null reference, normalize it with `Optional.ofNullable()` at an appropriate boundary.

## 8. Usage in Application Code

Keep callbacks short and have each branch express a single action. If the processing is complex, extract named methods so the call remains easy to read:

```java
Optional<Order> order = orderService.findOrder(orderId);
order.ifPresentOrElse(
        this::confirmOrder,
        () -> reportMissingOrder(orderId)
);
```

There is no need to write `if (optional.isPresent())` and then call `get()` just to split the two cases. `ifPresentOrElse()` directly expresses the condition and both actions. However, if you need multiple business branches, need to return a result, or need to combine several transformations, choose an appropriate control structure or `Optional` chain instead of cramming all logic into a lambda.

`ifPresentOrElse()` helps handle both states of an `Optional` completely at a single call site. Use the first callback for a present value and the second callback for the empty state; choose transformation or default-value methods when the goal is to produce data for further processing.
