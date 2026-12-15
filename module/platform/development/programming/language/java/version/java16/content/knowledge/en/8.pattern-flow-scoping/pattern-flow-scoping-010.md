# Pattern variables can be reassigned and the effectively final requirement for capture

Pattern matching for `instanceof` was finalized in Java 16. When you write `value instanceof String text`, Java checks the runtime type and creates the pattern variable `text` with static type `String`. According to JEP 394, a pattern variable is **not implicitly final**: after the pattern matches, it can be reassigned just like an ordinary local variable.

This directly affects variable capture in a lambda expression or nested class. Java allows capturing a local variable only if it is declared `final` or is *effectively final*. Because a pattern variable can be reassigned, it can be captured only when it is not reassigned after matching and therefore remains effectively final. Flow scoping determines whether the variable is in scope at the lambda's location; being effectively final determines whether the variable meets the capture requirement.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful in modern Java, alongside `record` and the Stream APIs. This lesson distinguishes reassigning a pattern variable, the effectively final condition, and safe capture in lambdas or nested classes. The examples use standardized syntax and do not rely on experimental or deprecated features.

## 1. Pattern variables can be reassigned

When a pattern matches, the pattern variable is initialized with the tested value. Afterward, another value of the same type can be assigned to the variable:

```java
static void normalize(Object value) {
    if (value instanceof String text) {
        System.out.println(text.strip());

        text = "default"; // Valid: pattern variables can be reassigned.
    }
}
```

`text` is a local variable declared by the pattern. From the moment the pattern matches, the variable can be reassigned like an ordinary local variable. Assigning `text` does not modify the original `value`; it only changes the value that the local name `text` refers to in the remainder of the scope.

If you need to create a processed value, declare a separate local variable:

```java
static String normalize(Object value) {
    if (value instanceof String text) {
        String normalized = text.strip();
        return normalized;
    }

    return "(empty)";
}
```

Here `text` holds the matched value, while `normalized` stores the separate processed result. Creating a new variable often makes the distinction between input data and the transformed value clearer; if there is no need to retain the original value, `text` can be reassigned.

## 2. Reassigning a variable is different from mutating an object

Being able to reassign a variable and being able to mutate an object are two different things. With a pattern variable referencing a mutable object, you can call methods that modify the object while also being able to assign a new reference to the variable:

```java
static void appendMarker(Object value) {
    if (value instanceof StringBuilder builder) {
        builder.append("!"); // Valid: mutates the state of the object.

        builder = new StringBuilder("new content"); // Also valid: reassigns the pattern variable.
    }
}
```

`builder.append("!")` changes the state of the current object. The statement `builder = new StringBuilder("new content")` changes the reference held by the local variable. Both are valid because a pattern variable is not implicitly final. If the variable is captured in a lambda, this reassignment makes it no longer effectively final.

Therefore, distinguish between the two operations:

- **Reassigning the variable:** changing the reference the variable points to. Pattern variables allow this operation.
- **Mutating the object:** calling methods that alter the object's internal state. This depends on the API and mutability of the object's type.

## 3. What is effectively final?

For ordinary local variables, Java permits capture in a lambda if the variable is declared `final` or is *effectively final*. An effectively final variable lacks the `final` modifier, but after being initialized or assigned a value along a definite flow, it is never reassigned.

Example:

```java
static void printGreeting() {
    String greeting = "Hello";

    Runnable task = () -> System.out.println(greeting);
    task.run();
}
```

`greeting` does not have the `final` keyword, yet it is not reassigned after initialization. Thus, it is effectively final and eligible for capture in the lambda.

A variable does not need to be initialized on its declaration line to be effectively final. If every branch assigns a value exactly once before use and there is no reassignment afterward, the variable can still be captured:

```java
static Runnable greetingTask(boolean morning) {
    String greeting;

    if (morning) {
        greeting = "Good morning";
    } else {
        greeting = "Good afternoon";
    }

    return () -> System.out.println(greeting);
}
```

Along each path, `greeting` is assigned one value before the lambda is created and is not modified afterward. The compiler can determine that the variable is effectively final.

## 4. Reassignment makes a regular variable no longer effectively final

If a local variable is reassigned after initialization, it is no longer effectively final and cannot be captured in a lambda:

```java
static void printGreeting() {
    String greeting = "Hello";
    greeting = "Hi there";

    Runnable task = () -> System.out.println(greeting);
    // Compile error: greeting is no longer effectively final.
}
```

If you need to create a lambda using a stable value, finalize the value before creating the lambda:

```java
static void printGreeting() {
    String greeting = "Hello";
    greeting = "Hi there";

    String capturedGreeting = greeting;
    Runnable task = () -> System.out.println(capturedGreeting);
    task.run();
}
```

`capturedGreeting` is not reassigned after initialization, so it is effectively final. The lambda captures this variable instead of capturing the mutable `greeting` variable. Being effectively final is determined over the entire relevant scope: whether the reassignment appears before or after the line creating the lambda, the variable is still ineligible for capture.

## 5. Capturing a pattern variable in a lambda

A pattern variable can be captured directly in a lambda if it is in scope and is not reassigned:

```java
import java.util.function.Function;

static void format(Object value) {
    if (value instanceof String text) {
        Function<String, String> addSuffix = suffix -> text + suffix;

        System.out.println(addSuffix.apply("!"));
    }
}
```

When the `instanceof` condition is true, `text` is created and is in scope inside the `if` body. In this example `text` is not reassigned, so it is effectively final and the lambda `addSuffix` can capture it directly. There is no need to declare an intermediate `final` variable just to satisfy the capture requirement.

If the pattern variable is reassigned before creating the lambda, it is no longer effectively final:

```java
import java.util.function.Supplier;

static Supplier<String> invalidSupplier(Object value) {
    if (value instanceof String text) {
        text = text.strip();
        return () -> text; // Compile error: text was reassigned.
    }

    return () -> "";
}
```

To both normalize and capture, create a derived variable that is not reassigned:

```java
import java.util.function.Supplier;

static Supplier<String> normalizedSupplierAfterReassignment(Object value) {
    if (value instanceof String text) {
        text = text.strip();
        String capturedText = text;
        return () -> capturedText;
    }

    return () -> "";
}
```

`text` is allowed to be reassigned, whereas `capturedText` is not reassigned so it is effectively final and can be captured.

A lambda can also be returned to execute after the method that created it has finished:

```java
import java.util.function.Supplier;

static Supplier<String> supplierFor(Object value) {
    if (value instanceof String text) {
        return () -> text.strip();
    }

    return () -> "(not a string)";
}
```

The lambda in the first branch captures the verified `text`. Because there is no reassignment, the variable is effectively final and capturing is valid. Calling `get()` later still uses the captured value, even though the `if` body has exited.

## 6. Capturing a pattern variable after a guard clause

Flow scoping can carry a pattern variable past an `if` statement if the non-matching branch ends with `return` or `throw`. Since the variable remains in scope after the guard, it can be captured afterward if it is not reassigned:

```java
import java.util.function.Supplier;

static Supplier<String> requireSupplier(Object value) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("value must be a String");
    }

    return () -> text.strip();
}
```

If the pattern does not match, the method throws an exception and does not create the lambda. If the method reaches the `return` statement, the pattern definitely matched; `text` is in scope and can be captured.

Two capture conditions must be satisfied:

1. **Scope:** the variable must be usable at the location where the lambda is declared. Flow scoping determines this for pattern variables.
2. **Effectively final:** the variable must be `final` or not reassigned after initialization. Pattern variables are not implicitly final, so you must check whether any reassignment occurs before or after the capture site.

## 7. Capturing in an anonymous class

Capture rules also apply to local nested classes or anonymous classes. Example using `Runnable`:

```java
static Runnable createTask(Object value) {
    if (value instanceof String text) {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(text.strip());
            }
        };
    }

    return () -> System.out.println("Not a string");
}
```

The anonymous class uses `text` from the enclosing scope. Because `text` is still in scope at the anonymous class declaration and is not reassigned, it is effectively final and capture is valid.

When using a local nested class or anonymous class, also avoid declaring a local variable with the same name as a captured variable in an overlapping scope. Use a different name for internal variables to keep the code clear and avoid violating local naming rules.

## 8. Pattern variables and captured derived variables

Sometimes a lambda should use a normalized or transformed value rather than the raw input value. In that case, create an effectively final derived variable:

```java
import java.util.function.Supplier;

static Supplier<String> normalizedValueSupplier(Object value) {
    if (value instanceof String text) {
        String normalized = text.strip();
        return () -> normalized;
    }

    return () -> "";
}
```

Here:

- `text` is the pattern variable; it can be reassigned if needed.
- `normalized` is an ordinary local variable, without `final` yet effectively final because it is not reassigned.
- The lambda captures `normalized`, so the returned value is the normalized content.

If you want to modify the value before creating the lambda, complete all assignments first and then create a new snapshot variable that is not reassigned, like `capturedGreeting` in the earlier example.

## 9. Do not confuse capture with state mutability

When a pattern variable is captured, it must be effectively final. If the variable is reassigned anywhere in the relevant scope, the lambda is no longer allowed to capture that variable:

```java
static Runnable invalidTask(Object value) {
    if (value instanceof String text) {
        return () -> {
            // text = "changed"; // If uncommented, capture becomes invalid because text is reassigned.
            System.out.println(text);
        };
    }

    return () -> System.out.println("Not a string");
}
```

The lambda can read `text` in this example because the variable is not reassigned. If the assignment inside the lambda is uncommented, `text` is no longer effectively final and the compiler reports an error at the capture site. If you need mutable state across lambda invocations, design a dedicated state object with an appropriate mutable API. Do not use a single-element array or holder solely to work around the effectively final rule when state can be modeled by a meaningful class.

In addition, `final`/effectively final constrains variable reassignment. For a reference variable, it does not automatically make the referenced object immutable or thread-safe. If multiple threads access and modify a mutable object, proper synchronization or a thread-safe data type is required.

## 10. Quick comparison table

| Variable kind | Can be reassigned? | Can be captured? | Condition |
|---|---|---|---|
| Pattern variable | Yes | Conditionally | Must be in valid flow scope and effectively final at the capture site. |
| Local variable declared `final` | No | Yes | Variable must be definitely assigned before capture. |
| Effectively final local variable | Not reassigned after value is established | Yes | No reassignment invalidating effectively final status. |
| Reassigned local variable | Yes | No | No longer effectively final. |
| `final` reference to mutable object | Reference cannot change | Yes | Object state can still change depending on API. |

## 11. Complete example

```java
import java.util.function.Function;
import java.util.function.Supplier;

public class PatternCaptureDemo {

    static Supplier<String> createSupplier(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("value must be a String");
        }

        String normalized = text.strip();
        return () -> normalized;
    }

    static String addSuffix(Object value, String suffix) {
        if (value instanceof String text) {
            Function<String, String> formatter = extra -> text + extra;
            return formatter.apply(suffix);
        }

        return "(not a string)";
    }

    public static void main(String[] args) {
        Supplier<String> supplier = createSupplier("  Java 16  ");
        System.out.println(supplier.get());

        System.out.println(addSuffix("Pattern", " matching"));
        System.out.println(addSuffix(16, " matching"));
    }
}
```

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check code at the Java 16 language level:

```bash
javac --release 16 PatternCaptureDemo.java
java PatternCaptureDemo
```

## 12. How to apply this in modern Java code

- You can reassign a pattern variable when needed; if you intend to capture it, do not reassign it after the pattern matches, and create a derived variable like `normalized` if you need a transformed value.
- Capture a pattern variable directly in a lambda or anonymous class when the variable is in valid flow scope.
- Pattern variables are not implicitly final; they can be captured only when effectively final. There is no need to create an intermediate `final` variable if the pattern variable itself is not reassigned.
- For ordinary local variables, capture only when declared `final` or effectively final.
- Complete any needed assignments before creating the lambda; if a stable snapshot is needed, create a new variable and do not reassign it.
- Distinguish reference finality from immutability or thread safety of the referenced object.

Pattern variables can be reassigned like ordinary local variables. When captured in a lambda or nested class, the variable must be in valid flow scope and effectively final, meaning it is not reassigned. If you need to transform a value and then capture it, create a separate derived variable and do not reassign it. Understanding both requirements enables safe use of lambdas and nested classes while retaining the benefits of flow scoping in Java 16 and modern Java versions.
