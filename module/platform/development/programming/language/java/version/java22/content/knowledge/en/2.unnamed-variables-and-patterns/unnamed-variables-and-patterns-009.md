# Using Unnamed Pattern Variables in switch and instanceof When Only a Type Check Is Needed

When checking the type of a value, a program sometimes only needs to know whether that value belongs to a certain type. If the matched value itself does not need to be used, naming the pattern variable creates a variable that the handling body leaves unused.

Java 22 finalized the **Unnamed Variables & Patterns** feature under JEP 456. The `_` symbol makes it possible to express that a pattern variable or pattern component is intentionally ignored. This style is especially useful in pattern `switch` statements/expressions and in nested patterns of `instanceof`.

The feature has been **final since Java 22** and can be used without enabling preview. The content below focuses on syntax that remains usable in modern Java.

## 1. Named Pattern Variables and Unnamed Pattern Variables

Pattern matching allows checking a type and, if matched, binding the value to a variable for further use.

Example with a named pattern variable:

```java
static String describe(Object value) {
    if (value instanceof String text) {
        return "String with " + text.length() + " characters";
    }

    return "Not a string";
}
```

Here, `text` is created when the `instanceof` condition matches and can be used inside the `if` branch. This form is appropriate when the program needs to call methods or read data from the matched object.

If you only need to confirm the type, you can write the pattern with `_`:

```java
static boolean isString(Object value) {
    return value instanceof String _;
}
```

`String _` still checks whether the value is a `String`, without creating a variable name to use. `_` clearly expresses that the program intentionally ignores the matched value.

For a simple type check at the top level, `value instanceof String` is already concise and valid syntax. The `value instanceof String _` form is useful when you want to express a type pattern without binding, especially when that pattern sits inside a larger pattern.

## 2. Using Unnamed Patterns in switch

Pattern switch lets you select a branch by the type of a value. When you only need to classify types without using the object in the branch, use `case Type _` instead of `case Type name`.

```java
static String category(Object value) {
    return switch (value) {
        case String _  -> "Text data";
        case Integer _ -> "Integer";
        case Number _  -> "Other numeric type";
        case null      -> "Null value";
        default        -> "Other data type";
    };
}
```

In the example:

- `case String _` selects the branch when the value is a string.
- `case Integer _` selects the branch when the value is an integer of type `Integer`.
- `case Number _` handles other subtypes of `Number` not handled by preceding branches.
- `case null` handles the `null` value separately.
- `default` handles the remaining values.

The branches only return classification info, so there is no need to bind the object to a variable. If a branch needs to read data, use a named pattern variable:

```java
static String describe(Object value) {
    return switch (value) {
        case String text  -> "String: " + text;
        case Integer number -> "Integer: " + number;
        case null -> "No value";
        default -> "Other type";
    };
}
```

### 2.1. Branch Order and Coverage

Type patterns have dominance/subtyping relationships. `Integer` is a subtype of `Number`, so the `case Integer _` branch must appear before `case Number _`. If `case Number _` is placed first, the subsequent `Integer` branch can never be selected and the compiler reports a dominated pattern.

```java
return switch (value) {
    case Number _  -> "A numeric value";
    // case Integer _ -> "Integer"; // Invalid: already dominated by Number
    default -> "Other value";
};
```

A type pattern does not match `null`. In a pattern switch, if the selector can be `null`, decide explicitly how to handle it using `case null` or ensure the input is non-null before switching. Do not assume `default` automatically substitutes for `case null`.

## 3. Using Unnamed Patterns in instanceof

`instanceof` is often used to check a type before performing an action. When you only need to know the type without needing the matched object, an unnamed type pattern can be used:

```java
static void logValue(Object value) {
    if (value instanceof String _) {
        System.out.println("Received a string");
    } else if (value instanceof Number _) {
        System.out.println("Received a numeric value");
    } else {
        System.out.println("Other data type");
    }
}
```

There is no variable named `String` or `Number` to reference inside the branch body. This style helps readers recognize that the purpose of the condition is purely type classification.

However, for standalone type checks, Java has long supported non-binding syntax:

```java
if (value instanceof String) {
    System.out.println("Received a string");
}
```

Both forms test the same condition. Therefore, choose the direct `instanceof String` syntax for simple checks; unnamed type patterns shine more clearly when they are a component of a record pattern or another pattern structure.

## 4. Ignoring Unused Components in Record Patterns

A useful case of unnamed patterns is checking the type of a component inside a record without needing to keep that component's value.

Suppose the system receives a data envelope whose payload can have various types:

```java
record Envelope(Object payload) {}

static boolean containsText(Object value) {
    return value instanceof Envelope(String _);
}
```

The pattern `Envelope(String _)` checks two conditions simultaneously:

1. `value` is an `Envelope` object.
2. The `payload` component of the record is a `String`.

The program does not need to read the string contents, so the component is represented by `_`. If you need to use the payload contents, name the pattern:

```java
static String extractText(Object value) {
    if (value instanceof Envelope(String text)) {
        return text;
    }

    return "";
}
```

Example combining keeping one component and ignoring another:

```java
record Response(int status, Object body) {}

static boolean isSuccessfulTextResponse(Object value) {
    return value instanceof Response(int status, String _)
            && status >= 200
            && status < 300;
}
```

`status` is named because the program needs to check the status code; `String _` merely confirms that body is a string without keeping its contents. This is a typical use of an unnamed pattern in `instanceof`.

## 5. When to Use `_` and When to Name It?

| Need | Appropriate Form | Reason |
| --- | --- | --- |
| Only classifying types in switch | `case String _` | The branch does not need to read the object |
| Simple type check with instanceof | `value instanceof String` | Direct type test syntax already suffices |
| Checking a record component while ignoring its value | `Envelope(String _)` | Confirms the type without creating an unnecessary binding |
| Needing to call methods or read data after matching | `instanceof String text` | Provides a variable to use in the branch |
| Checking one component while using another | `Response(int status, String _)` | Names only the data actually needed |

An easy rule of thumb to apply is: **only name a pattern variable when the handling logic needs to reference that value**. If the pattern only serves to verify a type or structure, `_` expresses the intent more accurately.

## 6. Rules to Remember

### 6.1. Cannot Read Values via `_`

The underscore is an ignore symbol, not an ordinary variable name. The following code is invalid:

```java
if (value instanceof String _) {
    // System.out.println(_); // Error: cannot reference unnamed pattern
}
```

If you need to access the object, declare a named variable:

```java
if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

### 6.2. Unnamed Patterns Do Not Skip Matching Conditions

In `String _`, the `String` part is still checked. `_` only omits storing the value into a named variable; it does not make the pattern match every type.

Similarly, in `Envelope(String _)`, the record must still be an `Envelope` and the `payload` component must still be a `String`. If payload is an `Integer` or `null`, this pattern does not match.

### 6.3. Do Not Confuse with default or a Universal Pattern

`case String _` only matches values of type `String`, whereas `default` handles cases not handled by other branches. Using `_` does not mean skipping the entire type check.

### 6.4. Feature Is Final Since Java 22

Unnamed Variables & Patterns was standardized in Java 22 under JEP 456. When compiling with JDK 22 or later, `--enable-preview` is not needed for this feature. You can target Java 22 when using a newer JDK:

```bash
javac --release 22 -d out Main.java
java -cp out Main
```

The command above illustrates compiling source code against the APIs and language rules of Java 22. If the project uses a different target version, choose the corresponding `--release` and ensure the deployment runtime supports that version.

## 7. Comprehensive Example

The following example combines pattern switch, `instanceof`, and record patterns to classify messages while keeping only the components actually needed:

```java
public class Main {
    record Message(Object body, String source) {}

    static String classify(Object input) {
        if (input instanceof Message(String _, String source)) {
            return "Text message from " + source;
        }

        return switch (input) {
            case String _  -> "Standalone string";
            case Integer _ -> "Standalone integer";
            case null      -> "No data";
            default        -> "Unsupported message";
        };
    }

    public static void main(String[] args) {
        System.out.println(classify(new Message("Hello", "API")));
        System.out.println(classify("Java"));
        System.out.println(classify(22));
        System.out.println(classify(null));
    }
}
```

In the first branch, `body` must be a string but its contents are not used, so the pattern uses `_`. `source` is named because the return result needs that information. In the switch, the branches only need to determine the type, so they use unnamed patterns.

## 8. References

- [JEP 456 — Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [Java 22 Language Changes — Oracle](https://docs.oracle.com/en/java/javase/22/language/java-language-changes.html)
- [Pattern Matching for switch — Java 22 Language Guide](https://docs.oracle.com/en/java/javase/22/language/pattern-matching-switch.html)
- [Pattern Matching for instanceof — Java 22 Language Guide](https://docs.oracle.com/en/java/javase/22/language/pattern-matching-instanceof.html)
