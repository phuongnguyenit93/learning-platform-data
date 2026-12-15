# Private Methods with Bodies in Interfaces (Java 9+)

## 1. Purpose

Since Java 9, interfaces can declare `private` methods with a body. This feature allows `default` methods and `static` methods in the same interface to share internal processing logic without duplicating code or exposing that helper as part of the public API.

There are two forms:

- **Private instance method:** can be called from other instance methods in the same interface, such as a `default` method or another private instance method.
- **Private static method:** can be called from other static and instance methods in the same interface.

Private methods are solely for internal implementation. Implementing classes, subclasses of implementing classes, and external code cannot call or inherit them.

**Special Note:** This content focuses on Java language rules that remain supported today. Private interface methods were introduced in Java 9 and remain a valid feature, not a legacy API. Examples use Java 9 syntax to verify the version where the feature was introduced; real-world projects should target a currently supported Java baseline.

## 2. Why Do Interfaces Need Private Methods?

Interfaces can provide shared behavior via `default` methods and shared utilities via `static` methods. When multiple methods need the same normalization or validation step, duplicating that logic makes code harder to maintain. If you turn the helper into a public method, users of the interface will see an implementation detail they do not need to use.

Private methods solve this case by keeping the helper inside the interface.

For example, two default methods need to normalize a string before producing a result:

- `formatForDisplay` wraps the content in brackets.
- `formatForAudit` adds a prefix used for logging.

Both call a private instance method `normalize`. When the normalization rule changes, only one place needs to be updated.

Similarly, a public static method can use private static helpers to validate data and shorten a string before returning the result.

## 3. Syntax and Access Rules

Private instance method:

```java
interface Example {
    default String display(String value) {
        return normalize(value);
    }

    private String normalize(String value) {
        return value == null ? "" : value.trim();
    }
}
```

Private static method:

```java
interface Example {
    static String preview(String value) {
        return shorten(value.trim());
    }

    private static String shorten(String value) {
        return value.length() > 12
                ? value.substring(0, 12)
                : value;
    }
}
```

Rules to remember:

1. A private interface method must have a body. It cannot be declared as an abstract method.
2. A private instance method is not `default`; it is an internal helper and is not inherited.
3. A private static method must include the `static` keyword and have a body.
4. A private method can only be accessed from implementation code inside the exact interface that declares it.
5. A private instance method can only be used in a context that has an object; it cannot be called directly from a static method.
6. A private static method does not require an object and can be called from static or instance methods within the same interface.
7. A private method does not become part of the contract that implementing classes must implement, nor can it be overridden by implementing classes.

In an interface, regular methods are public if not declared private. Therefore, explicitly write `private` when you want to restrict a helper to internal use within the interface.

## 4. Complete Example

The example below uses both a private instance method and a private static method. Two default methods call the instance helper `normalize`; the public static method calls the static helpers `requireText` and `shorten`.

Create the file `MessageFormatter.java`:

```java
package demo;

public interface MessageFormatter {
    String format(String value);

    default String formatForDisplay(String value) {
        return "[" + normalize(value) + "]";
    }

    default String formatForAudit(String value) {
        return "AUDIT:" + normalize(value);
    }

    private String normalize(String value) {
        if (value == null) {
            return "(empty)";
        }
        return value.trim().replaceAll("\\s+", " ");
    }

    static String preview(String value) {
        return shorten(requireText(value));
    }

    private static String requireText(String value) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
        return value.trim();
    }

    private static String shorten(String value) {
        return value.length() > 12
                ? value.substring(0, 12)
                : value;
    }
}
```

Create the implementing class `BasicFormatter.java`:

```java
package demo;

public final class BasicFormatter implements MessageFormatter {
    @Override
    public String format(String value) {
        return value == null ? "(empty)" : value.trim();
    }

    public static void main(String[] args) {
        MessageFormatter formatter = new BasicFormatter();

        System.out.println(
                formatter.formatForDisplay("  hello    world "));
        System.out.println(
                formatter.formatForAudit("  hello    world "));
        System.out.println(
                MessageFormatter.preview("  Java private methods "));
    }
}
```

Compile and run from the directory containing the `demo` folder:

```powershell
javac --release 9 -d out demo/MessageFormatter.java demo/BasicFormatter.java
java -cp out demo.BasicFormatter
```

Output:

```text
[hello world]
AUDIT:hello world
Java private
```

The example is compiled with `--release 9` to confirm the syntax from the Java version that introduced the feature. For real-world projects, choose `--release` according to the Java baseline your product currently supports; do not lower the target just to match old examples.

## 5. Distinguishing Private Instance and Private Static

| Characteristic | Private instance | Private static |
|---|---|---|
| Declaration | `private ReturnType name(...)` | `private static ReturnType name(...)` |
| Has current object | Has instance context | Not required |
| Called from default method | Yes | Yes |
| Called from static method | Not directly | Yes |
| Typical purpose | Share processing across default methods | Share utilities across static or instance methods |

In the example, `normalize` is an instance helper because it is used in the default methods. `requireText` and `shorten` are static helpers because they serve the static method `preview`.

Do not turn every helper into static out of habit. Choose the method kind according to the data and behavior the helper needs to access.

## 6. Limitations and Common Mistakes

- **Missing body:** a private method cannot declare only a signature and leave implementing classes to provide the body. It must have an implementation directly in the interface.
- **Confusing private with default:** `default` is a public instance method providing an implementation for implementing classes; a private instance method is only an internal helper.
- **Calling from an implementing class:** implementing classes cannot call `normalize`, `requireText`, or `shorten` in the example. They are neither inherited members nor part of the interface API.
- **Calling a private instance method from a static context:** a static method has no current instance on which to call a private instance helper. If the logic does not depend on instance state, consider a private static helper.
- **Using a helper as an extension point:** implementing classes cannot override a private method to alter the algorithm. If users of the interface need to customize behavior, design an appropriate public method, typically abstract or default depending on the contract.
- **Turning internal details into API:** if a helper only serves methods in the interface, keeping it private avoids committing to support a method that users do not need to call.

## 7. When Should You Use Them?

Use a private instance method when multiple instance methods in an interface need a shared processing step. Use a private static method when static or instance methods need a utility that does not depend on object state.

Appropriate use cases include:

- Normalizing or validating parameters shared across multiple default methods.
- Constructing part of a message, formatting, or transformation used by multiple methods in the interface.
- Splitting up the logic of a public static method without expanding the API surface.
- Keeping internal processing steps in one place to make bug fixes and rule changes easier.

Do not use a private method merely to split out a simple expression that is not reused. A helper should have a name that clearly describes its purpose and make the public/default methods easier to read.

## 8. Quick Check

When reviewing an interface with private methods, verify that:

1. Every private method has a body.
2. Private instance helpers are only called from instance contexts within the same interface.
3. Private static helpers are called without needing an object.
4. Implementing classes only depend on published public/default/static methods.
5. The example compiles with the project's target Java version.
6. Public/default methods preserve their contract after shared logic is extracted into helpers.

Private interface methods are a Java language feature added in Java 9 and remain a valid way to organize implementations today. They enable logic reuse inside an interface without exposing helpers in the public API.
