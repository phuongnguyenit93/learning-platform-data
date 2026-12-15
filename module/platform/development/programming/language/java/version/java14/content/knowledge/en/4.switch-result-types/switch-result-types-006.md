# `var` with `switch` Results and Type Information Limits (Java 14+)

## 1. Understanding the exact roles of `var` and `switch` expressions

Since Java 14, the `switch` expression has been a standard feature: each branch produces a value (or throws an exception), and the entire `switch` can appear on the right-hand side of an assignment. The `var` syntax for **local variable type inference** has existed since Java 10 and remains standard in modern Java. These two features can be combined:

```java
int code = 1;
var status = switch (code) {
    case 0 -> "Pending";
    case 1 -> "Processing";
    default -> "Unknown";
};
```

This is a **code snippet placed inside a method**, not a standalone program. Because all branches produce `String`, the compiler infers that the local variable `status` has **static type `String`**. You can call `status.length()`, `status.toUpperCase()`, and so on like any other `String` variable.

**`var` does not mean "any type," "dynamic type," or "preserving every possible branch type."** At compile time, Java determines **one concrete static type** for the variable from its initializer expression; after that, the type is fixed. For example:

```java
var status = switch (1) {
    case 0 -> "Pending";
    default -> "Ready";
};
status = "Done";     // Valid: still String
// status = 123;     // Invalid: cannot assign int to String
```

`var` only replaces writing the type name **when declaring a local variable with an initializer**. It is not syntax for declaring method return types or member fields.

## 2. Why `var` with `switch` can infer a different type than expected

There are two important situations under Java's typing rules:

**Case A — explicit target type**

```java
Number value = switch (code) {
    case 0 -> Integer.valueOf(7);
    default -> Double.valueOf(3.5);
};
```

In an assignment to a `Number` variable, `switch` is checked against the **target type `Number`**. Each branch provides a value compatible with `Number`; `value` has static type `Number` and can hold an `Integer` or `Double` object depending on the branch. `value.doubleValue()` is valid because it is a method on `Number`.

**Case B — initialization with `var`**

```java
var value = switch (code) {
    case 0 -> Integer.valueOf(7);
    default -> Double.valueOf(3.5);
};
```

Here, no programmer-declared target type exists. `switch` is evaluated as a **standalone expression** for type inference. Because both result expressions are convertible to numeric types, Java performs **numeric promotion**: `Integer` and `Double` are converted to appropriate numeric values, yielding **`double`**. Thus `var value` has the same static type as `double value`, and does **not** infer `Number`.

For example, when `code = 0`, Case A holds an `Integer(7)` object, while Case B yields a `double` with value `7.0`. This difference comes from **the compile-time typing context**, not from `var` dynamically changing types at runtime.

> Remember: an explicitly typed declaration like `Number value = switch (...) { ... };` supplies a target type. By contrast, `var value = switch (...) { ... };` must infer a type from all **result expressions** across the branches, including branches not taken in a particular run.

## 3. Type inference rules when `switch` is a standalone expression

When using `var` directly with `switch`, the following cases apply:

| Branch results | Typical inferred type | Example |
| --- | --- | --- |
| All have type `String` | `String` | `"A"` and `"B"` |
| All have type `int` | `int` | `1` and `2` |
| `boolean` / `Boolean` results | `boolean` when mixing both | `true` and `Boolean.FALSE` |
| Numeric results of different types | Numeric type after **numeric promotion** | `10` and `2.5` ⇒ `double` |
| Different non-numeric reference types | Common type determined by **least upper bound**, possibly including multiple interfaces | `String` and `StringBuilder` |
| One `throw` branch, others returning values | Type determined from the **value-producing branches** | `String` or throws an exception |

For reference types, the actual rules also involve *boxing*, *least upper bound*, and *capture conversion*. Do not conclude that `var` always picks `Object` or always picks "the type of the first branch." The compiler inspects **all usable result expressions**, not just the branch executed at runtime.

Another example of numeric promotion:

```java
int level = 0;
var score = switch (level) {
    case 0 -> 10;    // int
    default -> 2.5;  // double
};
System.out.println(score); // 10.0
```

Even though the selected branch returns the literal `10` (`int`), `score` has type `double` because the other branch yields `2.5`. At runtime, Java converts `10` to `10.0` to match the determined result type.

## 4. Complete example on JDK 17+

Save the entire program to **`Main.java`**:

```java
import java.util.List;

public class Main {
    public static void main(String[] args) {
        int mode = 0;

        // All branches return String -> var infers String.
        var label = switch (mode) {
            case 0 -> "Pending";
            case 1 -> "In progress";
            default -> "Other";
        };

        // All branches return int -> var infers int.
        var count = switch (mode) {
            case 0 -> 10;
            default -> 20;
        };

        // int + double -> numeric promotion -> double.
        var rate = switch (mode) {
            case 0 -> 10;
            default -> 2.5;
        };

        // With target type Number: retains Integer or Double object.
        Number boxedNumber = switch (mode) {
            case 0 -> Integer.valueOf(7);
            default -> Double.valueOf(3.5);
        };

        // Without target type: Integer + Double -> double.
        var promotedNumber = switch (mode) {
            case 0 -> Integer.valueOf(7);
            default -> Double.valueOf(3.5);
        };

        // Explicit target type communicates the API intent.
        List<String> names = switch (mode) {
            case 0 -> List.of("Java", "Switch");
            default -> List.of("Other");
        };

        // yield is also a switch result expression.
        var note = switch (mode) {
            case 0 -> {
                String prefix = "Level";
                yield prefix + " basic";
            }
            default -> "Other level";
        };

        System.out.println(label);
        System.out.println(count + 5);
        System.out.println(rate);
        System.out.println(boxedNumber.getClass().getSimpleName());
        System.out.println(promotedNumber);
        System.out.println(names.get(0));
        System.out.println(note);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Exact output:**

```text
Pending
15
10.0
Integer
7.0
Java
Level basic
```

**Explanation:** `label` is `String`; `count` is `int`; `rate` is `double`, so it prints `10.0`. On the same branch `mode = 0`, `boxedNumber` still holds an `Integer` object because the declaration has target type `Number`, whereas `promotedNumber` has primitive type `double` and prints `7.0`. `names` is explicitly declared as `List<String>`. The block with `yield` produces a `String` value for `note` just like a direct arrow branch returning a string.

The code above uses only stabilized syntax; no `--enable-preview` flag is needed.

## 5. Type information limits: a common type is not each branch's specific type

Suppose one branch returns `String` and another returns `StringBuilder`:

```java
int mode = 1;
var text = switch (mode) {
    case 0 -> "Ready";                     // String
    default -> new StringBuilder("Wait"); // StringBuilder
};

System.out.println(text.length()); // 4
// text.substring(0, 2);           // Cannot be used directly via inferred common type
```

This snippet is placed inside a method. Both `String` and `StringBuilder` implement the `CharSequence` interface, which defines `length()`. However, the variable `text` is not guaranteed to have **static type `String`** or **`StringBuilder`** individually; the compiler infers a common type under Java's rules (which may be an intersection type of multiple interfaces). Consequently, you cannot assume all class-specific APIs, such as `String.substring(...)`, are accessible via `text`.

If you want a clear type contract, declare:

```java
CharSequence text = switch (mode) {
    case 0 -> "Ready";
    default -> new StringBuilder("Wait");
};
System.out.println(text.length()); // Declared on CharSequence
```

If every branch **must** yield a `String`, normalize the result in each branch:

```java
String text = switch (mode) {
    case 0 -> "Ready";
    default -> new StringBuilder("Wait").toString();
};
System.out.println(text.substring(0, 2)); // String API available
```

Both approaches make intent transparent: use a common type when different string representations are needed, or use `String` when callers need the `String` API. Manually casting from the common type to `String` when unsure which branch ran can cause `ClassCastException`.

## 6. Generics and collections: `var` does not supply an API contract

When branches return different collection classes, the inferred type can be broader or more complex than the contract you intend to expose:

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

// Code snippet inside a method:
int mode = 0;
var list = switch (mode) {
    case 0 -> new ArrayList<String>(List.of("A"));
    default -> new LinkedList<String>(List.of("B"));
};
System.out.println(list.get(0)); // A
```

Both branches have `String` elements, yet they are two distinct concrete classes. Reference type inference can produce a common supertype of the classes, including interfaces or intersection types; you should not read `var` and assume it is specifically `ArrayList<String>`, `LinkedList<String>`, or strictly `List<String>`.

If the domain requirement is "a list of strings," write the target type explicitly:

```java
List<String> list = switch (mode) {
    case 0 -> new ArrayList<>(List.of("A"));
    default -> new LinkedList<>(List.of("B"));
};
```

This declaration makes the `List<String>` type contract immediately visible to readers and tells the compiler the target type when checking branches, which helps with generics, the diamond operator `<>`, and generic method calls such as `List.of(...)`.

Example to watch closely with generics:

```java
List<? extends Number> numbers = switch (mode) {
    case 0 -> List.of(1, 2);
    default -> List.of(2.5, 3.5);
};
System.out.println(numbers.get(0).doubleValue());
```

Target type `List<? extends Number>` lets the branches return lists of different concrete numeric types. If you change this declaration to `var numbers = ...`, generic inference depends on both branches and can involve wildcards or complex common types; **do not assume** the result is `List<Number>`.

## 7. `var` does not bypass compile-time type checking

In a `switch` expression, a single result type must be determined across all value-producing branches; `var` does not allow a variable to change its type per branch.

**Wrong: looking only at the branch selected at runtime and assuming the variable has that type.**

```java
int code = 0;
var item = switch (code) {
    case 0 -> "READY";
    default -> 500;
};
// item.toUpperCase(); // Invalid: inferred type is not guaranteed to be String
```

`String` and `int` are not the same type. Java evaluates the branches using boxing and common-type rules; at compile time `item` cannot be treated as `String` merely because `code = 0`. For example, `item.toString()` is valid via the common reference type, whereas `item.toUpperCase()` is not guaranteed to exist.

**Right: pick an explicit target type when results are genuinely heterogeneous.**

```java
Object item = switch (code) {
    case 0 -> "READY";
    default -> 500;
};
System.out.println(item); // READY
```

Use `Object` only when the contract truly permits multiple value kinds. In typical API design, prefer a more meaningful common type (`Number`, `CharSequence`, a domain interface, or a dedicated result type), or normalize branches to the same type.

**Wrong: declaring `var` without an initializer or assigning an incompatible type.**

```java
// var result; // Error: var requires an initializer expression

var result = switch (code) {
    case 0 -> "OK";
    default -> "FAIL";
};
// result = 42; // Error: result already has type String
```

`var` does not weaken type checking. It only omits writing the type name in the declaration.

## 8. Cases with `null`, `throw`, and `yield`

**Only `null`:** The type of the `null` literal is not enough to infer a type for `var`.

```java
// Intentionally invalid: all results are null
// var missing = switch (code) {
//     case 0 -> null;
//     default -> null;
// };
```

If business logic genuinely requires a nullable result, declare the type explicitly:

```java
String missing = switch (code) {
    case 0 -> null;
    default -> null;
};
```

This is valid Java, though a variable that is always `null` rarely has business value; the example serves to distinguish typing mechanisms, not as a design recommendation. When other branches return `String`, you should still enforce appropriate `null` checks before invoking methods on the result.

**`throw` branches:** A branch that only throws an exception has no result expression for type determination.

```java
static String commandName(int code) {
    return switch (code) {
        case 1 -> "START";
        case 2 -> "STOP";
        default -> throw new IllegalArgumentException("Invalid code");
    };
}
```

Here two branches produce `String`; the `default` branch completes by throwing an exception. If **every** branch only executes `throw`, the `switch` expression has no result expressions at all; that is a compile error, even when assigned to a variable with an explicit type.

**`yield` block branches:** The result type is taken from the expression **after `yield`**, not from intermediate variables inside the block.

```java
var description = switch (code) {
    case 0 -> {
        int id = 100;
        yield "ID-" + id;
    }
    default -> "None";
};
// description has type String.
```

`id` is `int`, yet the `yield` value is the string `"ID-100"`, so `description` is `String`. Do not use `break` or `return` instead of `yield` to produce a value from a `switch` expression block.

**Selector value and return value are separate concerns:** `var` affects the **result** type of `switch`, not the selector type inside `switch (selector)`. When the selector is `String` or `enum`, handle `null` according to the syntax and Java version in use; `var` adds no `null` handling of its own.

## 9. Exhaustiveness of `switch` is still mandatory when using `var`

A `switch` expression must guarantee a result for every valid case (or throw an exception). With an `int` or `String` selector and a finite set of constants, `default` is typically required.

```java
int month = 4;
var quarter = switch (month) {
    case 1, 2, 3 -> "Q1";
    case 4, 5, 6 -> "Q2";
    case 7, 8, 9 -> "Q3";
    case 10, 11, 12 -> "Q4";
    default -> throw new IllegalArgumentException("Invalid month");
};
```

`quarter` has type `String`; if `month` is `4`, the value is `"Q2"`. Using `var` **does not make** an incomplete `switch` exhaustive. With an `enum` selector, `default` can be omitted when the labels cover all enum constants at compile time.

## 10. When to choose `var` versus an explicit type

| Situation | Style to consider | Reason |
| --- | --- | --- |
| All branches return the same obvious type | `var label = switch (...) { ... };` | Concise, avoids repeating type names, easy to infer. |
| Branches return different numeric types | `double total = switch (...) { ... };` if `double` is needed | Makes numeric promotion rules and expected type explicit. |
| Branches return multiple subclasses of the same API | `Number number = ...` or `List<String> values = ...` | Clear type contract, fewer surprises when editing branches. |
| Generics or generic methods depend on target type | Declare explicit target type | Supports branch checking and intended generic inference. |
| A branch might return a different type in the future | Explicit type for the API contract | Type changes in branches are caught clearly at the assignment site. |
| Need methods specific to one concrete class | Normalize all branches to that class or use a suitable interface | `var` does not recover an API present on only one branch. |

Practical rule: **Use `var` when the result type is immediately obvious and matches how the variable is used. Use an explicit type when readers and the compiler benefit from seeing the result contract clearly—especially with mixed numbers, generics, or multiple implementing classes.**

## 11. Self-check

Consider the snippet inside a method:

```java
int choice = 1;
var response = switch (choice) {
    case 0 -> 10;
    case 1 -> 20L;
    default -> 30;
};
System.out.println(response);
```

1. What is the type of `response`? **`long`**, because `int` and `long` undergo numeric promotion.
2. What value is printed? **`20`**, because `choice = 1` selects the `20L` branch.
3. If `case 1 -> "20";`, is `response` still `long`? **No**. Having a string branch causes Java to apply reference/boxing rules for the standalone expression; the result is no longer a single numeric `long` type.
4. How do you ensure the variable is always `Number`? **Declare `Number response = switch (...)`** and ensure every branch returns a value compatible with `Number`, not a string.

**Key takeaway:** `var` infers a **single static type** from the entire `switch` expression at compile time. The `switch` result may be inferred differently when an explicit target type is present. Pay attention to numeric promotion, common reference types, generics, `null`, and `yield`; choose an explicit type when it expresses design intent more clearly.

### Official references

- [Java Language Specification — §15.28: switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28).
- [Java Language Specification — §14.4.1: Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.4.1).