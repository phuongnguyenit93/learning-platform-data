# Distinguishing New Resource Declarations from Referencing Existing Resources in try-with-resources

## Objective

In Java, `try-with-resources` manages the lifecycle of auto-closeable resources such as streams, readers, writers, sockets, or connections. When the `try` block finishes, Java automatically calls `close()` for each registered resource.

There are two ways to supply a resource in the `try` header:

1. **Declare a new resource directly in the header**: create the resource variable and initialize it there.
2. **Reference an existing resource variable**: create or obtain the variable beforehand, then pass that variable into the header so Java automatically closes it.

Referencing an existing variable has been supported since Java 9 and continues to work in modern Java versions such as Java 17+. The content below uses current syntax.

## 1. Requirement for an Object to Be a Resource

An object used in `try-with-resources` must implement `AutoCloseable`. `Closeable` extends `AutoCloseable`, so classes such as `BufferedReader`, `InputStream`, and `OutputStream` can also be used.

When the `try` block exits normally or due to an exception, Java automatically calls `close()` on non-null resources. Closing still occurs when the `try` body throws an exception or executes `return`.

## 2. Approach A — Declaring a New Resource in the Header

Syntax:

```java
try (ResourceType resource = createResource()) {
    // Use resource
}
```

Example:

```java
try (BufferedReader reader =
         new BufferedReader(new StringReader("Hello Java"))) {
    System.out.println(reader.readLine());
}
```

Characteristics:

- The `reader` variable is declared and initialized directly inside `try (...)`.
- The variable is scoped only to the `try` body; it cannot be accessed outside this block or in an attached `catch`/`finally`.
- Java automatically closes the object assigned to the variable when the `try` block finishes.
- A resource variable declared in the header cannot be reassigned inside the `try` body.

Use this approach when the resource is created at that location and only needs to be used within the `try` block. It clearly shows where the resource's lifecycle begins and ends.

## 3. Approach B — Referencing an Existing Resource Variable

Since Java 9, the header can contain the name of a previously declared variable:

```java
BufferedReader reader =
    new BufferedReader(new StringReader("Hello Java"));

try (reader) {
    System.out.println(reader.readLine());
}
```

In this case, `reader` is not redeclared. The header registers the exact object referenced by the variable so Java automatically closes it when the `try` block ends.

The referenced variable must be `final` or *effectively final*:

- **`final`**: declared with the `final` keyword and assigned a value only once.
- **Effectively final**: does not require the `final` keyword, but after initialization there is no reassignment or increment/decrement of the variable.

Example of an effectively final variable:

```java
BufferedReader reader =
    new BufferedReader(new StringReader("Hello Java"));

// Do not reassign reader after the initialization line.
try (reader) {
    System.out.println(reader.readLine());
}
```

It can also be declared explicitly as `final`:

```java
final BufferedReader reader =
    new BufferedReader(new StringReader("Hello Java"));

try (reader) {
    System.out.println(reader.readLine());
}
```

If the variable is reassigned after initialization, it is no longer effectively final and cannot be used in this reference form. The following example does not compile:

```java
BufferedReader reader =
    new BufferedReader(new StringReader("First"));

reader = new BufferedReader(new StringReader("Second"));

// Compile error: reader is no longer effectively final.
try (reader) {
    System.out.println(reader.readLine());
}
```

A reference header requires a valid variable; you cannot replace the variable name with an arbitrary object-creation call such as `try (createReader())`. If you want to create the resource directly in the header, use the declaration form in section 2.

## 4. Comparing the Two Approaches

| Criterion | New Declaration in Header | Reference to Existing Variable |
|---|---|---|
| Where created/initialized | Directly in the header | Before the `try` statement |
| Syntax | `try (Reader r = create())` | `try (r)` |
| Variable declaration | Header creates a new variable | Does not redeclare the variable |
| Final requirement | Variable in header cannot be reassigned | Existing variable must be `final` or effectively final |
| Variable scope | Only inside the `try` body | Follows the original declaration scope |
| Automatic closing | Yes | Yes |
| State after block ends | Variable is out of scope | Variable remains in scope, but resource is closed |

An important distinction is that **variable scope** and **object lifecycle** are two separate concerns. With the reference form, the variable name may still be visible after the `try` block, but the object it points to has already been closed. Do not continue reading, writing, or using that resource as if it were still open.

## 5. Complete Java Example

The following example runs on Java 17+. It demonstrates one resource declared in the header and one resource created beforehand and referenced in the header.

Create the file `TryWithResourcesModes.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;

public class TryWithResourcesModes {
    public static void main(String[] args) throws IOException {
        // Approach A: create and declare the resource in the header.
        try (BufferedReader declared = new BufferedReader(
                new StringReader("created in try header"))) {
            System.out.println("declared: " + declared.readLine());
        }

        // Approach B: create the variable first, then reference that variable.
        BufferedReader existing = new BufferedReader(
                new StringReader("created before try"));

        try (existing) {
            System.out.println("existing: " + existing.readLine());
        }
    }
}
```

Compile and run:

```bash
javac TryWithResourcesModes.java
java TryWithResourcesModes
```

Stdout output:

```text
declared: created in try header
existing: created before try
```

In the second example, `existing` is effectively final because there is no reassignment after initialization. The `try (existing)` statement uses the exact object created earlier and automatically closes it when the block ends.

## 6. Combining Both Forms in One Header

A resource list can contain both referenced variables and newly declared variables. Items are separated by semicolons:

```java
BufferedReader existing =
    new BufferedReader(new StringReader("existing"));

try (
    existing;
    BufferedReader created = new BufferedReader(
        new StringReader("created in header"))
) {
    System.out.println(existing.readLine());
    System.out.println(created.readLine());
}
```

Java processes resources from left to right when initializing or registering them, and closes them in reverse order. In the example above, `created` is closed first, then `existing`.

Each resource should be registered only once in the same list. Avoid manually calling `close()` inside the `try` body without a specific reason, because Java will still perform automatic closing when exiting the block.

## 7. Lifecycle and Exception Handling Rules

- Java closes resources when the `try` block ends, even if the body throws an exception or executes a `return`.
- With multiple resources, the closing order is the reverse of the declaration/registration order. This rule ensures that the resource opened last is closed first.
- Resource closing completes before control enters the corresponding `catch` or `finally` block.
- If the `try` body throws an exception and `close()` also throws an exception, the exception from `close()` is recorded as a *suppressed exception* on the primary exception. These can be inspected with `getSuppressed()`.
- If there is no primary exception but `close()` throws an exception, the closing exception may propagate outward and must be handled according to the method signature or with `catch`.

The reference form does not transfer object ownership via Java's type system; it only registers the object so the `try` block calls `close()`. Therefore, use `try (existing)` only when this block is genuinely responsible for closing the resource. If another part of the program still needs the resource to remain open, do not register it in this block.

## 8. Common Mistakes

1. **Referencing a reassigned variable**: the variable is no longer effectively final, so the compiler rejects `try (reader)`. Use a variable that is not reassigned or create an appropriate separate resource variable.
2. **Using the resource after the block ends**: the variable may still be in scope, but the object is already closed. Restrict usage to the resource's lifecycle.
3. **Confusing referencing with creating**: `try (reader)` does not create a new reader, does not copy the reader, and does not re-invoke a factory. It uses the exact object currently referenced by the variable.
4. **Putting a non-closeable object in the header**: the resource type must implement `AutoCloseable`; otherwise, the code does not compile.
5. **Closing the same resource multiple times**: avoid both manually calling `close()` in the body and registering the same resource in the header, or registering the same object twice.
6. **Assuming a referenced variable is declared automatically in the header**: `try (reader)` only uses an existing variable; the variable must be declared and initialized beforehand and satisfy the `final`/effectively final condition.

## 9. Which Approach Should You Choose in Practice?

- Choose **new declaration in the header** when the `try` block creates the resource itself and manages its entire lifecycle. This keeps initialization, usage, and closing in one place.
- Choose **referencing an existing variable** when the resource was created earlier or received from another method, and the `try` block takes responsibility for closing it. This avoids creating an extra intermediate variable just to put the resource into `try-with-resources`.
- If the resource needs to stay open after the `try` block, do not register it in that block; place resource management in a scope with an appropriate lifecycle.

Both forms use the same automatic closing mechanism of `try-with-resources`. The differences lie in where the variable is declared, the final requirement for a referenced variable, and the scope in which the variable name can be used.