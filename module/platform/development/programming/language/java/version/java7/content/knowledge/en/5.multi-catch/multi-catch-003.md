# Java 7 — Multi-catch: Parent–Child Relationship Restriction Between Combined Types

## 1. Core rule

Since Java 7, a `catch` block can handle **multiple exception types** using the `catch (A | B | C e)` syntax. The critical condition is that **no two types in the same alternatives list may have one type be a subtype of the other**.

Examples:

- **Valid:** `catch (IOException | SQLException e)` because `IOException` and `SQLException` are distinct branches under `Exception`; neither inherits from the other.
- **Invalid:** `catch (FileNotFoundException | IOException e)` because `FileNotFoundException extends IOException`.
- **Invalid:** `catch (IOException | Exception e)` because `IOException extends Exception`.
- **Valid with respect to type relationship:** `catch (FileNotFoundException | EOFException e)` because both classes are children of `IOException` yet are **not** parent/child of one another. Whether the `try` block can actually throw both checked exceptions is a separate check.

This is a **compile-time rule**, in effect in modern Java and not behavior limited to Java 7. The rule is specified in [Java Language Specification §14.20 — The try statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20).

### 1.1. Hierarchy diagram to visualize relationships

```text
Throwable
├── Exception
│   ├── IOException
│   │   ├── FileNotFoundException
│   │   ├── EOFException
│   │   └── FileSystemException
│   │       └── NoSuchFileException
│   ├── SQLException
│   └── RuntimeException
│       ├── IllegalArgumentException
│       │   └── NumberFormatException
│       └── IllegalStateException
└── Error
```

Read the diagram in two ways:

1. **A subclass falls within the catching scope of its superclass.** `catch (IOException e)` already catches `FileNotFoundException`, `EOFException`, and `NoSuchFileException`.
2. **Two branches sharing an ancestor does not mean they have a parent/child relationship with each other.** `FileNotFoundException` and `EOFException` both extend `IOException` without extending each other, so they can appear together in a multi-catch if both can occur.

The rule applies to **indirect inheritance**, not only direct `extends`. For example, `NoSuchFileException` is a descendant of `IOException` via `FileSystemException`; therefore `catch (NoSuchFileException | IOException e)` is still invalid.

## 2. Why does Java forbid parent and child in the same multi-catch?

Consider the following code (intentionally **not compiling**):

```java
try {
    throw new java.io.FileNotFoundException("report.csv");
} catch (java.io.FileNotFoundException | java.io.IOException e) {
    System.err.println(e.getMessage());
}
```

`FileNotFoundException` is already a kind of `IOException`. If the exception is `FileNotFoundException`, the `IOException` branch matches too; declaring both alternatives in the same `catch` is redundant with respect to the type relationship.

The compiler **rejects it even if you reverse the order**:

```java
try {
    throw new java.io.FileNotFoundException("report.csv");
} catch (java.io.IOException | java.io.FileNotFoundException e) {
    System.err.println(e.getMessage());
}
```

Swapping the order does not eliminate the subtype relationship. Here, the `|` syntax itself represents **a union of exception types**, not a prioritized dispatch list. If you want different behavior per subtype, you must use separate `catch` clauses in the proper order.

The compiler message typically reads something like **“Alternatives in a multi-catch statement cannot be related by subclassing”**; the exact wording varies by JDK version. This is a **compile-time** error: the program produces no valid class file to run.

## 3. Distinguishing three cases: parent–child, sibling, and unrelated branches

| Alternative A | Alternative B | Together in `catch (A \| B e)`? | Reason |
| --- | --- | --- | --- |
| `FileNotFoundException` | `IOException` | **No** | A is a subtype of B. |
| `IOException` | `Exception` | **No** | A is a subtype of B. |
| `NoSuchFileException` | `IOException` | **No** | A is an indirect subtype of B. |
| `NumberFormatException` | `IllegalArgumentException` | **No** | A is a subtype of B. |
| `IllegalArgumentException` | `RuntimeException` | **No** | A is a subtype of B. |
| `IOException` | `SQLException` | **Yes** | Two distinct branches under `Exception`. |
| `FileNotFoundException` | `EOFException` | **Yes** | Both under `IOException`, but neither is a subtype of the other. |
| `IllegalArgumentException` | `IllegalStateException` | **Yes** | Two distinct branches under `RuntimeException`. |
| `IOException` | `SecurityException` | **Yes** | No parent/child relationship; evaluate checked/unchecked handling policy appropriately. |
| `IOException` | `IOException` | **No** | Repeats the exact same type, adding no new cases. |

**Note:** “Yes” in the table means only that it **passes the type-relationship condition**. A program must also pass *checked exception* analysis, the set of exceptions throwable inside `try`, and preceding `catch` clauses. For example, if `try` has no execution path capable of throwing `SQLException`, the compiler can report that the checked `SQLException` is never thrown and reject that multi-catch. Therefore, **“two types do not inherit from each other” is a necessary but not sufficient condition** for every snippet to compile.

## 4. Proper fixes aligned with business intent

### Option A — If handled identically, catch an appropriate parent type

When child exceptions of `IOException` **all require the same policy**, catch only `IOException`:

```java
try {
    java.nio.file.Files.readString(java.nio.file.Path.of("config.txt"));
} catch (java.io.IOException e) {
    System.err.println("Cannot read config: " + e.getMessage());
}
```

This snippet is placed inside a method; the filename is an example. It uses `Files.readString` available on JDK 17+. `IOException` covers `NoSuchFileException`, `FileNotFoundException`, and other descendants in the I/O family if they occur. There is no need to write `IOException | NoSuchFileException`.

**Trade-off:** a broader parent type may catch I/O errors you did not initially anticipate. This is a policy decision: if every I/O failure is handled the same way, catching the parent makes sense; if each type needs different behavior, see Option B.

### Option B — If handled differently, use multiple `catch` blocks

You can use **multiple separate `catch` clauses**, placing the specific subtype **before** the supertype:

```java
try {
    java.nio.file.Files.readString(java.nio.file.Path.of("config.txt"));
} catch (java.nio.file.NoSuchFileException e) {
    System.err.println("Config file is missing");
} catch (java.io.IOException e) {
    System.err.println("Other I/O error: " + e.getMessage());
}
```

The missing-file case gets specialized handling, while other I/O errors are handled in the broader branch. If you reverse the order:

```java
try {
    java.nio.file.Files.readString(java.nio.file.Path.of("config.txt"));
} catch (java.io.IOException e) {
    System.err.println("I/O failure");
} catch (java.nio.file.NoSuchFileException e) {
    System.err.println("Missing file");
}
```

The second snippet **intentionally fails to compile** because the preceding `catch (IOException)` already catches every `NoSuchFileException`. This is an error in **ordering between catch blocks**, distinct from a **parent/child error inside a single multi-catch**. When splitting blocks, subtype precedes supertype; when combining with `|`, subtype and supertype **cannot** appear together in any order.

### Option C — If two exceptions belong to independent branches and share handling, use multi-catch

```java
try {
    java.nio.file.Files.readString(java.nio.file.Path.of("config.txt"));
    databaseOperation();
} catch (java.io.IOException | java.sql.SQLException e) {
    System.err.println("Operation failed: " + e.getMessage());
}
```

This is **illustrative code inside a method** where `databaseOperation()` is project-defined and can throw `SQLException`. Both `IOException` and `SQLException` are checked exceptions with no parent/child relationship. If both errors share the same behavior (such as logging with a consistent error code and returning a failure), multi-catch reduces duplication.

In real applications, avoid wrapping an overly long `try` block if it becomes hard to tell which operation failed. Use specific exceptions with proper context and messages when crossing service/API boundaries.

### Option D — To combine sibling subtypes, verify exception throwability as well

Both `FileNotFoundException` and `EOFException` sit under `IOException` rather than under each other, so you can write:

```java
static void readSample(boolean missing)
        throws java.io.FileNotFoundException, java.io.EOFException {
    if (missing) {
        throw new java.io.FileNotFoundException("missing.txt");
    }
    throw new java.io.EOFException("unexpected EOF");
}

static void handleSample(boolean missing) {
    try {
        readSample(missing);
    } catch (java.io.FileNotFoundException | java.io.EOFException e) {
        System.err.println(e.getClass().getSimpleName() + ": " + e.getMessage());
    }
}
```

These are **two methods to be placed inside a class**, not a standalone Java file. Both checked exceptions can be thrown by `readSample`, so neither is rejected by the “never thrown” check. If multiple subtypes share handling and **you do not need to distinguish them**, catching `IOException` is also a simple option; list subtypes only when you want to restrict the handled error set explicitly.

## 5. Complete Java 17+ program

The standalone example below has two checked error sources: a file-read failure via `FileNotFoundException` (a subtype of `IOException`) and a data-operation error via `SQLException` (another branch under `Exception`). Both are handled by one valid `catch`.

Create the file **`MultiCatchHierarchyDemo.java`**:

```java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.sql.SQLException;

public class MultiCatchHierarchyDemo {
    static void perform(String task) throws IOException, SQLException {
        switch (task) {
            case "read" -> throw new FileNotFoundException("report.csv");
            case "query" -> throw new SQLException("database unavailable");
            default -> { }
        }
    }

    static String run(String task) {
        try {
            perform(task);
            return "success";
        } catch (IOException | SQLException ex) {
            return ex.getClass().getSimpleName() + ": " + ex.getMessage();
        }
    }

    public static void main(String[] args) {
        System.out.println("read -> " + run("read"));
        System.out.println("query -> " + run("query"));
        System.out.println("other -> " + run("other"));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 MultiCatchHierarchyDemo.java
java MultiCatchHierarchyDemo
```

**Exact stdout:**

```text
read -> FileNotFoundException: report.csv
query -> SQLException: database unavailable
other -> success
```

Detailed explanation:

1. `perform` declares `throws IOException, SQLException`. The `"read"` branch throws a `FileNotFoundException` object, which is a child of `IOException`; the `"query"` branch throws `SQLException`.
2. In `run`, `catch (IOException | SQLException ex)` is valid because the two alternatives have no subtype relationship with each other. `FileNotFoundException` is caught via the parent type `IOException`, while `SQLException` is caught directly.
3. `ex.getClass().getSimpleName()` reflects the **actual runtime type** of the error object, so the first line displays `FileNotFoundException` even though that subtype is not listed in the multi-catch.
4. The `"other"` branch throws no exception and the method returns `"success"`.
5. The switch arrow syntax `->` is used for the Java 17 example; it was standardized in Java 14. **The multi-catch type-relationship rule is still the rule from Java 7 and applies on modern JDKs.**

The example intentionally **throws exceptions directly in code** so the results are deterministic without needing a real database or file. Real applications must connect operations to real I/O/DB and manage resources with try-with-resources where appropriate.

## 6. Type rules for the `catch` variable and inheritance impact

In:

```java
catch (IOException | SQLException ex) {
    System.err.println(ex.getMessage());
}
```

`ex` has a **common declared type inferred by the compiler from the alternatives** (following the *least upper bound*, LUB, rule); the actual runtime object still retains its original class. Therefore:

- Common operations such as `ex.getMessage()`, `ex.getCause()`, `ex.getClass()`, or `ex.printStackTrace()` work.
- You cannot assume `ex` is always `SQLException` to call methods exclusive to `SQLException` without determining the type first. If specialized behavior is genuinely needed, split the `catch` or check the type at the appropriate boundary.
- **The variable `ex` in a multi-catch is implicitly `final`.** Writing `ex = new IOException();` inside `catch (IOException | SQLException ex)` is a compile error. This rule does not depend on type relationships; it is a general property of multi-catch.
- All alternatives must be valid exception types (`Throwable` or subtypes of `Throwable`). You cannot place `String`, primitive types, or arbitrary type variables in a catch parameter's type position.

Do not use `catch (Exception e)` just to dodge type-relationship errors in every situation: `Exception` can catch much more broadly than intended, including many `RuntimeException`s that signal programming bugs. Choose the handling layer and exception types according to the contract.

## 7. Two other compile checks to distinguish

### 7.1. Can the checked exception actually be thrown?

The following example is **intentionally wrong** because `SQLException` is a checked exception and `try` has no operation capable of throwing it:

```java
try {
    System.out.println("hello");
} catch (java.sql.SQLException e) {
    System.err.println(e.getMessage());
}
```

That is an **exception throwability** error (*exception analysis*), not a parent/child error in multi-catch. If you add `SQLException` to a multi-catch where `try` cannot throw it, the type-relationship check may still pass, yet the code still fails to compile.

For `RuntimeException` (unchecked), the compiler does not always require proving `try` can throw that exact type; however, broadly catching unchecked exceptions merely to avoid error declarations often hides root causes of bugs and reduces design clarity.

### 7.2. Has a previous `catch` block already caught the exception?

A `try` can have multiple `catch` blocks. The compiler also checks whether an alternative in a later block is shadowed by an earlier block. Example:

```java
try {
    java.nio.file.Files.readString(java.nio.file.Path.of("config.txt"));
} catch (java.io.IOException e) {
    System.err.println("I/O error");
} catch (java.nio.file.NoSuchFileException | java.io.EOFException e) {
    System.err.println("More specific I/O error");
}
```

This snippet is **intentionally wrong**: `IOException` in the earlier catch already covers both subtypes in the later catch. Even though `NoSuchFileException` and `EOFException` have no subtype relationship with each other, the later block can never receive those cases after the parent catch.

When checking a multi-catch, follow a **two-layer order**: (1) inside the `A | B | C` list itself, is there any parent/child pair; (2) can each alternative originate from `try` without already being completely intercepted by an earlier catch?

## 8. Custom project exceptions: indirect relationships also count

Suppose an application defines its own exception hierarchy:

```java
class ApplicationException extends Exception {
    ApplicationException(String message) {
        super(message);
    }
}

class ValidationException extends ApplicationException {
    ValidationException(String message) {
        super(message);
    }
}

class PaymentValidationException extends ValidationException {
    PaymentValidationException(String message) {
        super(message);
    }
}

class RemoteServiceException extends ApplicationException {
    RemoteServiceException(String message) {
        super(message);
    }
}
```

These are **illustrative class declarations**, placed in the same Java file without a `public` class if you want to test compiling them. Consider these catch combinations:

| Combination | Valid under subtype rules? | Explanation |
| --- | --- | --- |
| `ValidationException \| PaymentValidationException` | **No** | `PaymentValidationException` is a direct subtype of `ValidationException`. |
| `ApplicationException \| PaymentValidationException` | **No** | There is an **indirect** subtype relationship. |
| `ValidationException \| RemoteServiceException` | **Yes** | Two distinct branches under `ApplicationException`. |
| `PaymentValidationException \| RemoteServiceException` | **Yes** | Neither class inherits from the other. |

If all `ApplicationException` errors simply need to be logged and return an application error code, `catch (ApplicationException e)` alone may be enough. If **validation errors** require a different response from **external service errors**, use separate `catch` blocks (or a multi-catch among unrelated types if they genuinely share the same handling).

Do not invent a “common superclass” merely to make a multi-catch valid; an exception hierarchy should reflect real business semantics and behavior, not just syntax convenience.

## 9. Procedure to fix “Alternatives cannot be related by subclassing”

When you get this compile error for `catch (A | B | C e)`:

1. **Open the exception definitions and hierarchy.** Find every pair of alternatives where one `extends` the other, even across multiple levels; do not judge solely by class names.
2. **If handled identically**, keep the appropriate parent type and remove the redundant child type from the union. For example, `IOException | FileNotFoundException` → `IOException`.
3. **If handled differently**, split into multiple `catch` clauses; order specialized types before general types.
4. **If you want to keep multi-catch**, combine only types that have no subtype relationship with each other. Sibling types can still be combined.
5. **Check checked-exception throwability** in `try` and ordering against preceding catches; these are errors independent of parent/child relationships.
6. **Compile on the target JDK**, test the error branches, and verify that exceptions are handled at the proper business level. Be sure to preserve stack trace/cause when translating exceptions across layers instead of logging only an error string.

### Common misconceptions

**“Putting the child class before the parent class in `catch (Child | Parent e)` is valid.”** False: the condition does not depend on order inside the union.

**“Two classes extending the same parent cannot be multi-caught.”** False: it is only forbidden when **one alternative is a subtype of another alternative**; sibling types remain valid.

**“As long as they are checked exceptions, they can always be combined.”** False: you must first check subtype relationships, throwability from `try`, and catch ordering.

**“`IOException | FileNotFoundException` catches more errors than `IOException`.”** False: every `FileNotFoundException` is already an `IOException`.

**“Catching `Exception` is the standard fix for any broken multi-catch.”** Not recommended: it overly widens the caught error set and can hide bugs if placed at the wrong handling layer.

**“The runtime always converts an exception to the parent type when caught via a parent type.”** False: `ex` still points to the original object; `getClass()` and the stack trace reflect the actual type.

**“Fixing the subtype list is enough; there's no need to inspect `try`.”** False: the compiler also checks whether checked exceptions can actually be thrown.

## 10. Self-check questions

**1.** Is `catch (IOException | NoSuchFileException e)` valid? — **No**. `NoSuchFileException` is an indirect subtype of `IOException`.

**2.** Does `catch (FileNotFoundException | EOFException e)` pass the type-relationship condition? — **Yes**. The two classes are siblings under `IOException`, though `try` must still be able to throw both checked exceptions.

**3.** Does changing `catch (IOException | FileNotFoundException e)` to `catch (FileNotFoundException | IOException e)` fix the error? — **No**, order does not remove the inheritance relationship.

**4.** A method has `catch (FileNotFoundException e)` followed by `catch (IOException e)`; is that valid? — **It can be valid** if the `try` block can throw those I/O exception types. This catches the specific type first and the general type second.

**5.** With `catch (IOException | SQLException e)`, can you assign `e = new IOException()` inside the block? — **No**, a multi-catch variable is implicitly declared `final`.

**6.** Is `NumberFormatException | IllegalArgumentException` valid? — **No**. `NumberFormatException extends IllegalArgumentException`.

**7.** If two errors require two different responses, should you force them into a single multi-catch? — **No need**. Use two separate catch blocks or design intentional branching logic.

## Official documentation

- [JLS Java 17 §14.20 — The try statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): definition of multi-catch, subtype pair constraint, and implicitly `final` catch parameter.
- [JLS Java 17 §11.2 — Compile-time checking of exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html#jls-11.2): checked exception analysis, catchable exception types, and preceding catches.
- [dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): multi-catch examples and the rule that alternatives must not inherit from one another.

**Remember:** Within **the same multi-catch**, exception types must have **no parent/child relationship with one another**, even indirectly. If one type already covers another, catch the parent type; if specialized handling is needed, split into multiple catches in the right order; if types belong to independent branches and share the same handling, multi-catch is the right choice.
