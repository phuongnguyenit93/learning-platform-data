# `try-with-resources` in Java: Variable Scope and `null` Resource References

## 1. Objectives and Core Rules

`try-with-resources` was introduced in Java 7 to **close resources automatically**. A resource must have a type implementing `AutoCloseable` (or a subinterface, such as `Closeable`). After the `try` body finishes, Java calls `close()` for each managed resource, even when the `try` block exits due to an exception or `return`, according to current language rules.

Two details must be understood clearly:

1. **Variable scope:** a resource variable **declared directly in `try (...)`** is accessible only in the remainder of the resource specification and inside the **`try` block body**. It is not automatically in scope in `catch`, `finally`, or code following `try`.
2. **`null` resources:** if a resource is initialized with a `null` reference, `try-with-resources` **does not call `close()`** on that resource. A `null` reference **does not cause the `try` body to be skipped** and does not cause a `NullPointerException` during the closing step. However, if code inside actually invokes a method on the `null` reference, Java can still throw `NullPointerException` as usual.

```java
try (java.io.InputStream input = null) {
    System.out.println("The try body still runs");
} // input == null so there is no close() to call
```

The snippet above is **valid** and prints one line. However, allowing `null` resources does not mean you should actively design APIs to return `null` to indicate failure to open a resource: normally, resource-opening errors should be expressed clearly via exceptions or contract-defined results.

**Version distinction:** Java 7 supports **declaring new variables** in `try (...)`. Since Java 9, **previously declared variables** can be used if they are `final` or *effectively final*. Both approaches still work in Java 17+.

## 2. Scope of a Variable Declared Inside `try (...)`

### 2.1. Where Can the Variable Be Used?

Example with `BufferedReader`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        String line = reader.readLine();  // valid: reader is in scope
        System.out.println(line);
    }

    // System.out.println(reader); // COMPILE ERROR: reader is out of scope
}
```

This is an **illustrative method**, not a standalone program. At compile time, the variable `reader` exists only within the lexical scope defined by the language.

- In the resource specification, `reader` is in scope **from its declaration position to the right**, so a later-declared resource variable can reference an earlier variable, provided all assignment and type rules are satisfied.
- In the **`try` body**, you can call `reader.readLine()`, pass `reader` as an argument, and inspect the resource's state.
- In `catch` or `finally` attached to that `try-with-resources`, **you cannot refer directly to the name `reader`** if it was declared only inside the parentheses.
- In statements after the entire `try-with-resources`, the name `reader` is likewise no longer in scope.
- This rule is a **compile-time variable-name scoping rule**, distinct from whether the object is still referenced by another variable or has already been closed.

**Do not equate “variable leaves scope” with “the object immediately disappears”.** `close()` is a resource-release operation per the API contract, whereas an object's lifetime in memory is determined by reachability and the JVM's memory management.

### 2.2. Cannot Use the Variable in `catch` and `finally`

**Intentionally invalid** example (solely to illustrate the compile error):

```java
// try (BufferedReader reader = Files.newBufferedReader(path)) {
//     System.out.println(reader.readLine());
// } catch (IOException e) {
//     System.out.println(reader); // error: reader is not in scope of catch
// } finally {
//     System.out.println(reader); // error: reader is not in scope of finally
// }
```

By the time `catch` or `finally` of `try-with-resources` runs, the resources managed in the header have already undergone closing according to the construct's rules. Therefore, even if you move the variable to an outer scope so it remains accessible, you **must not assume the resource is still open in `catch` or `finally`**.

If you need to inspect errors, use the caught **exception object**, information from variables declared outside `try`, or immutable data collected while the resource was still open; do not rely on reusing an already-closed resource.

### 2.3. Referencing an Earlier Resource from a Later Resource

A variable declared earlier in the header can be used to create a subsequent resource. Example:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readText(Path path) throws IOException {
    try (java.io.InputStream input = Files.newInputStream(path);
         BufferedReader reader = new BufferedReader(
                 new InputStreamReader(input, StandardCharsets.UTF_8))) {
        System.out.println(reader.readLine());
    }
}
```

Here, `input` is in scope within `reader`'s initialization expression. On exit, Java attempts to close `reader` first and then `input`, because resources are closed in **reverse order of declaration**.

**Ownership note:** `BufferedReader`/`InputStreamReader` are wrappers that can close the underlying stream. Registering `input` separately in the header as well can lead to repeated close calls on the underlying stream. Many standard streams handle repeated closing fairly safely, yet **not every `AutoCloseable` is required to have an idempotent `close()`**. If a wrapper fully owns the underlying stream, usually only the topmost wrapper needs to be managed per the API contract. The illustration here aims to explain **variable scope**, not to encourage closing the same resource twice.

## 3. Resource Variables Declared in the Header Are Implicitly `final`

A variable declared as follows:

```java
try (TrackedResource resource = new TrackedResource("r")) {
    resource.work();
    // resource = new TrackedResource("other"); // COMPILE ERROR
}
```

`TrackedResource` is an illustrative class with `close()` shown in the full program below.

The `resource` variable declared in the header is **implicitly final**, meaning Java does not permit assigning a new reference to it in the `try` body. This ensures resource closing cannot be broken by accidentally switching the variable to point to another object.

**However, `final` on a reference variable does not mean an immutable object.** You can still call `resource.work()` or methods that mutate the object's state if the resource type allows it. `final` only prohibits changing the reference stored in that variable.

If you need to use multiple distinct resources, declare each resource with its own name or structure separate `try-with-resources` blocks instead of trying to reassign a header variable.

## 4. Since Java 9: Using Resources Declared Outside `try`

### 4.1. Syntax and Scope

If you already have a `final` or *effectively final* resource variable (initialized and never reassigned), since Java 9 you can reference it **directly** in the resource specification:

```java
TrackedResource external = new TrackedResource("external");

try (external) { // Java 9+, still valid on Java 17+
    external.work();
}

System.out.println(external.isClosed()); // true in the TrackedResource example
```

Unlike `try (TrackedResource external = ...)`:

- The `external` variable was declared **before `try`**, so the variable's scope still extends to the end of the enclosing block where it was declared.
- `try (external)` merely registers the existing reference as a resource to be closed automatically; it **does not declare a new variable** named `external`.
- After `try` finishes, **the name `external` is still accessible**, yet the resource **has already been closed**. Still having access to the reference **does not mean** you can continue reading/writing the resource.
- Because `external` is used as a resource, Java requires it to have a type compatible with `AutoCloseable`, be assigned a value before use, and be `final` or *effectively final*.

**Effectively final** means in this context that the variable is not reassigned after initialization, even without writing the `final` keyword:

```java
TrackedResource resource = new TrackedResource("one");
try (resource) {
    resource.work();
}
// resource = new TrackedResource("two"); // if written, the variable
// ceases to be effectively final and the entire try(resource) becomes invalid
```

Even if the reassignment appears **after** the `try` block, that assignment still disqualifies the variable from being *effectively final* for use as a resource in `try (resource)`. If you genuinely must switch to a different resource, redesign the ownership and scope of each resource.

### 4.2. In Java 7/8 a New Variable Must Be Declared in the Header

```java
TrackedResource external = new TrackedResource("external");

try (TrackedResource managed = external) {
    managed.work();
}
// external is still in scope, yet the object it points to has been closed
```

This form compiles since Java 7 because the header still contains a **new resource variable declaration**, `managed`. The concise `try (external)` syntax appeared only in Java 9. Both forms remain supported; there is no need to use the older technique when a project targets Java 17+, though you should distinguish version milestones clearly when reading source code.

### 4.3. Arbitrary Expressions Cannot Be Used in the Resource List

An element in the resource specification is a **resource variable declaration** or a **variable access** (under Java 9+ rules). It is not a slot for arbitrary expressions.

```java
// Valid:
try (TrackedResource r = openResource()) {
    r.work();
}

// Valid since Java 9, if existing is final/effectively final:
try (existing) {
    existing.work();
}

// Invalid:
// try (openResource()) { ... } // neither a resource declaration nor a variable access
```

These examples are **syntax illustrations inside a method** with `openResource()`, `existing`, and `TrackedResource` defined accordingly; they are not standalone runnable programs. If you want to manage a value returned from a method, **assign it to a variable in the header**.

## 5. Resources Receiving `null`: What Really Happens?

### 5.1. `null` Is Not Automatically Closed

Per Java rules, after resource specification initialization completes, `try-with-resources` **calls `close()` only on resources initialized with a non-`null` value**.

```java
try (java.io.InputStream input = null) {
    System.out.println(input == null); // true
}
```

The output prints `true`, with no call to `input.close()` and no `NullPointerException` from the resource-closing step.

This applies both to **newly declared** resources and to **pre-existing** references in Java 9+'s `try (existing)`:

```java
java.io.InputStream maybeInput = null;

try (maybeInput) {
    System.out.println("still in try");
}
```

This syntax is valid on Java 17+ because `maybeInput` is an *effectively final* variable. Even though the reference is `null`, the `try` body **still executes normally**.

### 5.2. A `null` Reference Still Fails If Used as an Object

```java
try (java.io.InputStream input = null) {
    input.read(); // throws NullPointerException due to calling read() on null
}
```

This error occurs **inside the `try` body**, not from the resource-closing mechanism. `try-with-resources` does not synthesize an object in place of `null`, does not verify that a resource is usable, and does not replace a null check required by an API contract.

If the `try` block throws `NullPointerException` as above, cleanup still runs for **the other non-`null` resources** that were opened successfully; the `null` resource simply has nothing to close.

### 5.3. Multiple Resources with One `null` Reference

```java
try (TrackedResource first = new TrackedResource("first");
     TrackedResource middle = null;
     TrackedResource third = new TrackedResource("third")) {
    first.work();
    third.work();
    System.out.println(middle == null); // true
}
```

Steps:

1. Create `first` and execute its constructor (e.g., prints `open first`).
2. Initialize `middle = null`; there is no object to close.
3. Create `third` and execute its constructor (prints `open third`).
4. Execute the **`try` body** with two real resources; `middle` being `null` **does not prevent** the body from running.
5. On block exit, close `third` first, skip `middle`, then close `first`.

The closing order is based on **reverse declaration order**, not on whether a resource was actually used in the `try` body.

### 5.4. Should a `null` Resource Be Used to Represent "Nothing to Do"?

Only when the API **explicitly specifies** that the absence of a resource is a valid state. In many situations, using `null` to mean “failed to open file” hides the cause and pushes failures to unrelated places.

If a factory can return `null` by contract, handle it explicitly before use:

```java
TrackedResource candidate = openOptionalResource();

if (candidate == null) {
    return; // or another handling branch per business requirements
}

try (candidate) { // Java 9+
    candidate.work();
}
```

This is an **illustrative** snippet inside a `void`-returning method with a factory `openOptionalResource()`. The Java 7/8 equivalent can be written `try (TrackedResource managed = candidate)`. When an application **does not accept `null`**, checking early with `Objects.requireNonNull(...)` and a clear message helps catch contract violations closer to initialization.

## 6. Complete Java 17+ Program: Observing Scope and `null`

Create the file **`ResourceScopeNullDemo.java`**:

```java
public final class ResourceScopeNullDemo {

    static final class TrackedResource implements AutoCloseable {
        private final String name;
        private boolean closed;

        TrackedResource(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        void work() {
            if (closed) {
                throw new IllegalStateException("resource already closed");
            }
            System.out.println("use " + name);
        }

        boolean isClosed() {
            return closed;
        }

        @Override
        public void close() {
            closed = true;
            System.out.println("close " + name);
        }
    }

    public static void main(String[] args) {
        System.out.println("--declared--");

        try (TrackedResource first = new TrackedResource("first");
             TrackedResource middle = null;
             TrackedResource third = new TrackedResource("third")) {
            first.work();
            third.work();
            System.out.println("middleNull=" + (middle == null));
        }

        System.out.println("--existing--");

        TrackedResource external = new TrackedResource("external");
        try (external) {
            external.work();
        }
        System.out.println("externalClosed=" + external.isClosed());

        System.out.println("--null--");

        TrackedResource missing = null;
        try (missing) {
            System.out.println("bodyRuns=" + (missing == null));
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac ResourceScopeNullDemo.java
java ResourceScopeNullDemo
```

**Exact stdout:**

```text
--declared--
open first
open third
use first
use third
middleNull=true
close third
close first
--existing--
open external
use external
close external
externalClosed=true
--null--
bodyRuns=true
```

### Explaining the Output

- In `--declared--`, only `first` and `third` invoke constructors, so only `open first` and `open third` appear. The variable `middle` exists in scope but holds `null`, so no object is opened.
- `middleNull=true` confirms the `try` body still runs despite `middle == null`.
- `close third` appears before `close first`, matching the **reverse initialization order** rule. There is no `close middle` line.
- In `--existing--`, the `external` variable was declared **before** `try (external)`, so it remains usable after the block. Yet `externalClosed=true` confirms the object has been closed.
- In `--null--`, the `missing` variable is `null` and causes no error from `try-with-resources`; the `try` body still prints `bodyRuns=true`. There is no object on which to call `close()`.

This demonstration program uses `AutoCloseable.close()` throwing no checked exceptions, so no `catch` or `throws` is required. In real programs, you must handle checked exceptions thrown by **operations in the `try` block** or by **`close()`** of the resource type being used.

## 7. Closing Timing, `catch`, `finally`, and Exceptions

### 7.1. `close()` Happens Before `catch`/`finally` of the Same Construct

```java
try (TrackedResource resource = new TrackedResource("r")) {
    resource.work();
} catch (RuntimeException e) {
    System.out.println("Failure: " + e.getMessage());
} finally {
    System.out.println("After resource cleanup");
}
```

This snippet is an **illustration inside a method** assuming `TrackedResource` is like the full example. For successfully opened resources, Java proceeds to close the resources upon leaving the `try` body, and only then enters the `catch`/`finally` handlers of this construct. Resources are also closed when the `try` body terminates abnormally, except in situations where the process/JVM cannot continue executing normal cleanup operations (e.g., forcible termination).

Therefore, `finally` is not a place to “wait a moment and close again” for the same resource; avoid calling `close()` repeatedly unless the API guarantees safety and there is a clear business reason.

### 7.2. If Resource Initialization Fails

If multiple resources are initialized sequentially and an initializer throws an exception:

- Previously **successfully initialized** resources are closed.
- The resource whose initializer failed has no registered object to close from that initialization.
- Subsequent initializers **do not run**, and the `try` body does not run either.
- If closing an earlier resource throws an error, those errors can be recorded as **suppressed exceptions** on the primary exception.

This mechanism helps avoid leaking resources opened before another resource-opening operation failed.

### 7.3. Errors in the `try` Body and Errors in `close()`

Suppose the `try` block throws error A and then `close()` throws error B. Java prioritizes propagating error A outward and attaches B via `A.getSuppressed()`. If there is no error A yet `close()` fails, the closing error can be thrown outward under `try-with-resources` rules.

**A `null` resource produces no `close()` error**, because no `close()` call occurs. However, `null` **does not prevent** errors caused by other resources or by the `try` body. To handle errors properly, log or inspect both the primary exception and any suppressed exceptions rather than preserving only `getMessage()`.

Conceptual example:

```java
try (java.io.InputStream input = null) {
    throw new IllegalStateException("operation failed");
} catch (IllegalStateException e) {
    System.out.println(e.getMessage()); // operation failed
    System.out.println(e.getSuppressed().length); // 0 in this example
}
```

Here there is no second error because `input` is `null` and there are no other resources.

## 8. Scope and Lifecycle Are Not the Same Concept

| Case | Where Is the Variable Usable? | Is the Resource Automatically Closed? |
| --- | --- | --- |
| `try (Resource r = open())` | Header from declaration to the right, and `try` body | Yes, if `r != null` |
| `try (Resource r = null)` | Same as above | Does not call `close()` for `r` |
| `Resource x = open(); try (x)` (Java 9+) | Enclosing block where `x` is declared | Yes, if `x != null` |
| `Resource x = null; try (x)` (Java 9+) | Enclosing block | Does not call `close()` for `x` |
| `Resource x = open(); try (Resource r = x)` (Java 7+) | `r` only in header/`try` body, `x` stays in outer block | Object is managed and closed via `r` |
| `try` variable has left scope | Cannot be accessed by that variable name | Closing was already handled per rules upon leaving `try`; scope is not GC |

**Common point of confusion:** If you declare `Resource x` outside `try` and use `try (x)`, after the `try` block you can still syntactically invoke a method on `x`, yet you may receive a runtime error because **the resource has already been closed**. Conversely, if you declare `r` in the header, the compiler disallows using the name `r` after the block, even though the underlying object might still have a reference held elsewhere.

## 9. Common Mistakes

### 9.1. Assuming `null` Causes `try-with-resources` to Skip the Block Body

False. `try-with-resources` still executes the `try` body if the initializers finish normally, even when one or more resource values are `null`. It only skips the **corresponding `close()` call** for the `null` resource.

### 9.2. Assuming `null` Automatically Causes an NPE During Cleanup

False. Java checks whether a resource is non-`null` before calling `close()`. A `NullPointerException` can come from **calling a method on the `null` reference in the `try` body** or elsewhere, not from closing a `null` resource.

### 9.3. Trying to Access Header Variables in `catch`, `finally`, or Afterward

Wrong regarding lexical scope; the code does not compile. If you need to keep an **external reference**, declare the variable outside; just remember the object may already be closed.

### 9.4. Assuming `final` Prevents All Mutations of the Object

False. `final` prevents the variable from pointing to another object; it does not make the resource immutable. `close()` can change state or release a connection/file.

### 9.5. Confusing Java 7 and Java 9 Version Milestones

`try (Resource r = open())` is syntax from Java 7. `try (existingVariable)` requires Java 9+ (with a `final` or *effectively final* variable). When a project sets `--release 8`, you cannot place an existing variable directly in the header even when running on a newer JDK.

### 9.6. Declaring Outside for Convenience and Forgetting It Was Closed

Retaining **scope** does not extend the **useful lifetime** of the resource. Once `try (resource)` finishes, continuing to call `read()`/`write()` may throw an exception or behave per contract. Do not reuse a closed resource unless the API permits it.

### 9.7. Closing the Same Underlying Resource Multiple Times

If a wrapper closes the underlying stream and that stream is also registered separately in the same header, two close calls may reach the same underlying resource. `AutoCloseable` **does not mandate** that `close()` be idempotent; define **a single owner responsible for closing** according to the API contract.

### 9.8. Forgetting That `close()` Can Also Throw Exceptions

`AutoCloseable.close()` declares `throws Exception`; implementers may use a narrower checked exception type or none at all. Check the actual resource type, `close()` signature, and exceptions to handle. Do not swallow close errors and lose the primary cause.

### 9.9. Writing `try (methodReturningResource())`

This is not a valid resource declaration or variable access. Write `try (Resource r = methodReturningResource())`. Previously declared variables can be used directly only when version and `final`/*effectively final* rules are met.

## 10. Self-Check Exercises

**Question 1.** In `try (InputStream in = open()) { ... }`, can `in.close()` be called in a `finally` attached to this `try`?  
**Answer:** You cannot refer to **the name `in`** in `finally` because header variables are not in that scope. Moreover, Java already closes it automatically upon leaving the `try` body, so you should not close it manually again.

**Question 2.** Does `try (InputStream in = null) { System.out.println("X"); }` print `X`?  
**Answer:** Yes. `null` does not automatically skip the `try` body, and Java does not call `close()` on `null`.

**Question 3.** If one resource in the list is `null` and two others are non-null, does Java skip closing all three?  
**Answer:** No. Java skips only the `null` resource and closes the remaining ones in reverse order of initialization.

**Question 4.** From which Java version does `Resource r = open(); try (r) { ... }` work? Afterward, is `r` still in scope?  
**Answer:** Java 9+ if `r` is `final` or *effectively final*. `r` remains in scope of the outer block, yet the object has already been closed upon exiting `try`.

**Question 5.** Why might `try (r)` fail to compile if `r = openAnother();` appears afterward?  
**Answer:** Because `r` is no longer *effectively final*; the condition for using an existing variable is not met.

**Question 6.** Is `try (Resource r = open()) { ... } catch (Exception e) { System.out.println(r); }` valid?  
**Answer:** No. `r` is declared in the resource specification, so it is not in scope inside `catch`.

**Question 7.** After `try (existingResource)`, should you continue calling `existingResource.work()` merely because the variable still exists?  
**Answer:** Do not assume so. Scope remains, yet the resource may already be closed; you must follow the lifecycle specified by the API.

## 11. Summary and Official Documentation

**Core idea:** In `try-with-resources`, **variable-name scope** and **resource state** are two distinct concepts. A variable declared in the header is in scope only in the header from its declaration onward and in the `try` body; an existing variable used directly in the header in Java 9+ stays in the outer scope, yet the object is still closed. **`null` values are not closed and do not cause the `try` body to be skipped.** With multiple resources, Java closes only non-`null` objects in **reverse order**; exceptions during cleanup are handled under `try-with-resources` rules.

Current authoritative sources:

- [Java Language Specification 17, `14.20.3 — `try`-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): initialization, reverse closing order, skipping `null` values, exception handling.
- [Java Language Specification 17, `6.3 — Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se17/html/jls-6.html#jls-6.3): scope of variables declared in a resource specification.
- [Java SE 17 API — `AutoCloseable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` interface and contract regarding idempotence/exceptions.
- [Oracle — Java 9 Language Changes: More Concise Try-with-resources](https://docs.oracle.com/javase/9/language/): using previously declared `final` or *effectively final* variables.