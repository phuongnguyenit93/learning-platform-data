# Naming, redeclaring, and avoiding shadowing of pattern variables

Pattern matching for `instanceof` was finalized in Java 16. Syntax such as `value instanceof String text` checks the runtime type and declares the pattern variable `text` right inside the expression. This variable is a local variable; its name follows Java's local variable scoping and declaration rules.

A common point of confusion is that a pattern variable's scope is determined by control flow. It might exist only in the `if` body, be usable on the right-hand side of `&&`, or remain in scope after `if` if the non-matching branch ends with `return` or `throw`. Consequently, a name that seems to have gone out of scope at a closing curly brace can sometimes still be in use in the remainder of the method.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful alongside `record` and the Stream APIs. This lesson focuses on choosing meaningful names, cases where duplicate declarations are rejected by the compiler, reusing names in disjoint scopes, and avoiding field shadowing. The examples use standardized syntax and continue to apply in modern Java.

## 1. A pattern variable is a local variable

In the following example, `text` is the pattern variable name and has static type `String` once the check matches:

```java
static void printValue(Object value) {
    if (value instanceof String text) {
        System.out.println(text.strip());
    }
}
```

Because it is a local variable, a pattern variable must obey local variable naming and scoping rules:

- You cannot declare another local variable with the same name in a scope where the pattern variable is visible.
- You cannot reuse a method parameter name as a pattern variable name within the same method.
- You can use the same name in disjoint, non-overlapping scopes.
- A pattern variable can shadow a field of the same name; when you need to access the field, use `this.fieldName`.

The compiler evaluates the effective scope of a pattern variable according to flow scoping, so you must read both the condition and control-flow branches before deciding whether a name is already in use.

## 2. Choosing names based on data meaning

A pattern variable name should describe the value's role after the type check. This helps readers understand the data being processed without inferring it from the Java type.

```java
if (value instanceof String command) {
    System.out.println(command.strip());
}

if (value instanceof CharSequence sequence) {
    System.out.println(sequence.length());
}

if (value instanceof Integer retryCount) {
    System.out.println(retryCount + 1);
}
```

Some suggestions:

- Use `command`, `userName`, `message`, or `path` when the value has a specific domain meaning.
- Use a name reflecting the abstraction when checking an interface, such as `sequence` for `CharSequence`.
- Avoid overly generic names like `x`, `obj`, or `s` when there are multiple conditions or patterns in the same method.
- Do not redundantly repeat the type name such as `stringValue` if a domain name is clearer.

For example, `value instanceof String command` is easier to understand than `value instanceof String s` when the value represents a command to process.

## 3. Do not redeclare a name in an overlapping scope

While a pattern variable is in scope, you cannot declare another local variable with the same name in a nested inner block:

```java
static void normalize(Object value) {
    if (value instanceof String text) {
        String text = text.strip(); // Compile error: name text is already declared.
        System.out.println(text);
    }
}
```

The reason is that `text` is already a local variable in scope inside the `if` body. A second `String text` declaration would create two local variables with the same name in overlapping scopes. Java does not allow this declaration.

Use a different name for the processed result:

```java
static void normalize(Object value) {
    if (value instanceof String text) {
        String normalized = text.strip();
        System.out.println(normalized);
    }
}
```

The name `normalized` also clarifies that this is the value normalized from `text`, rather than a variable representing the original input object.

## 4. Do not reuse a method parameter name

A pattern variable cannot have the same name as a parameter already declared in the same method:

```java
static void print(Object text) {
    if (text instanceof String text) { // Compile error: collides with parameter name.
        System.out.println(text.strip());
    }
}
```

The parameter `text` is already in method scope. Name the pattern variable after its specific role or rename the parameter:

```java
static void print(Object value) {
    if (value instanceof String text) {
        System.out.println(text.strip());
    }
}
```

Naming the unverified input `value` and the type-matched value `text` clearly conveys the state of the data.

## 5. Flow scoping can extend past `if`

An easy case to overlook is a guard clause. A pattern variable can remain in scope after `if` if the non-matching branch ends with `return` or `throw`:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        return "(empty)";
    }

    // text is still in scope after if.
    return text.strip();
}
```

In this snippet, if the pattern does not match, the method ends with `return`. If execution reaches the final statement, the pattern definitely matched and `text` remains in scope.

Consequently, redeclaring `text` after the guard is also invalid:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        return "(empty)";
    }

    String text = "default"; // Compile error: text is still in scope.
    return text;
}
```

Use another name such as `normalized`, `fallback`, or `displayText`, depending on the actual meaning:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        return "(empty)";
    }

    String normalized = text.strip();
    return normalized;
}
```

Do not determine scope merely by looking at curly braces. Check which branch can continue and which condition proved the pattern matched.

## 6. Names can be reused in disjoint scopes

When two pattern variables have non-overlapping scopes, Java allows reusing the same name. For example, two independent `if` statements can declare the same name in their respective bodies:

```java
static void describe(Object value) {
    if (value instanceof String candidate) {
        System.out.println("String: " + candidate.strip());
    }

    if (value instanceof Integer candidate) {
        System.out.println("Integer: " + candidate);
    }
}
```

`candidate` in the first `if` body and `candidate` in the second `if` body belong to two disjoint scopes. The first pattern variable is no longer in scope upon reaching the second `if` body, so there is no duplicate declaration in an overlapping region.

Even so, if two types represent different roles, distinct names like `text` and `number` can make the code easier to read. Reusing names is valid when scopes are disjoint, though not always the clearest choice.

## 7. Distinguishing duplicate declaration from field shadowing

Java does not allow redeclaring a local variable in an overlapping local scope. However, a local variable can shadow a field of the same name:

```java
class UserProfile {
    private final String name = "Name stored in profile";

    void print(Object value) {
        if (value instanceof String name) {
            System.out.println(name);      // Pattern variable.
            System.out.println(this.name); // Field of the current object.
        }
    }
}
```

Inside the `if` body, the name `name` refers to the pattern variable. The field `name` is shadowed for unqualified access. Use `this.name` to access the current object's field.

Although valid, giving a pattern variable the same name as a field often forces readers to distinguish between two data sources. You can choose a more specific name:

```java
class UserProfile {
    private final String name = "Name stored in profile";

    void print(Object value) {
        if (value instanceof String suppliedName) {
            System.out.println(suppliedName);
            System.out.println(this.name);
        }
    }
}
```

The name `suppliedName` clarifies that the passed-in string differs from the name stored in the profile.

## 8. Watching variable names in compound conditions

Flow scoping allows using a pattern variable on the right-hand side of `&&` when the left-hand side matches:

```java
if (value instanceof String text && !text.isBlank()) {
    System.out.println(text.strip());
}
```

Do not declare another pattern variable with the same name on the right-hand side. Use a different name if you need to check another object:

```java
if (value instanceof String text
        && anotherValue instanceof String description
        && !text.isBlank()
        && !description.isBlank()) {
    System.out.println(text + ": " + description);
}
```

With `||`, a positive pattern on the left-hand side is not guaranteed to have matched when the right-hand side is evaluated. Negating the pattern can invert that rule:

```java
if (!(value instanceof String text) || text.isBlank()) {
    return;
}

System.out.println(text.strip());
```

Here, `text` can be used on the right-hand side because the right-hand side runs only when the negation is false, meaning the original pattern matched. After `if`, the variable remains in scope because the invalid branch ends with `return`. Therefore, `text` cannot be redeclared in the rest of the method.

## 9. Common naming mistakes and how to fix them

| Case | Why it is a problem | Fix |
|---|---|---|
| Declaring a local variable with the same name inside a body containing a pattern variable | Two overlapping scopes | Name the result differently, such as `normalized`. |
| Pattern variable matches a parameter name | The parameter is already in method scope | Use `value` for the input and a type/domain-meaningful name for the pattern. |
| Redeclaring a name after a guard clause | Flow scoping can extend past the `if` statement | Use a different name or remove the unnecessary declaration. |
| Pattern variable matches a field name | Valid, but the field is shadowed | Use a descriptive name like `suppliedName` or access the field with `this.name`. |
| Using overly generic names for multiple patterns | Hard to tell which value is being processed | Name by role, such as `command`, `sequence`, `retryCount`. |

## 10. Complete example

```java
class PatternVariableNamingDemo {
    private final String name = "Profile name";

    void describe(Object value, Object details) {
        if (value instanceof String suppliedName
                && !suppliedName.isBlank()) {
            String normalizedName = suppliedName.strip();
            System.out.println(normalizedName);
        }

        if (details instanceof String description) {
            System.out.println(description.strip());
        }

        if (value instanceof Integer retryCount) {
            System.out.println("Retry count: " + retryCount);
        }

        if (value instanceof String profileName) {
            System.out.println("Supplied name: " + profileName);
            System.out.println("Profile name: " + this.name);
        }
    }

    String requireText(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("value must be a String");
        }

        String normalized = text.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("value must not be empty");
        }

        return normalized;
    }
}
```

Names such as `suppliedName`, `description`, `retryCount`, `profileName`, and `normalized` indicate the specific role of each variable. Each pattern variable has its own scope per condition; the variable `text` in `requireText` remains in scope after the guard, so the processed result is named `normalized`.

## 11. How to apply this in modern Java code

- Name a pattern variable after the role of the data once its type is confirmed.
- Treat a pattern variable as a local variable when checking for name conflicts with parameters and other local variables.
- Account for flow scoping when using guard clauses; the name may remain in scope after `if`.
- Reuse names only when scopes are disjoint and the code remains easy to read.
- Avoid field shadowing if it makes it hard for readers to distinguish input data from object state; use `this.fieldName` when accessing fields.
- Choose a new name for a transformed value instead of redeclaring the pattern variable's name.

Clear naming and accurate understanding of scope help avoid duplicate declaration errors, reduce confusion when reading compound conditions, and keep Java code maintainable. These rules continue to apply to `instanceof` pattern matching in modern Java.
