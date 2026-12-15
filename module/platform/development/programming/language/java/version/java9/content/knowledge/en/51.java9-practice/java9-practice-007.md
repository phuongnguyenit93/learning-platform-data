# Refactoring Interfaces, Generics, and Resource-Closing Blocks in Java 9+

## 1. Problem Statement and Goals

Suppose a Java application reads lines from a file, parses each line into a domain object, and hands the results to downstream components. Over several releases, the codebase can suffer from three simultaneous issues:

- **Bloated interfaces:** multiple `default` methods duplicate line-reading and conversion logic; making shared helpers `public` accidentally turns them into part of the public API that library consumers can call directly.
- **Weak generics:** using raw `List` types, casting at runtime, or accepting only exact `List<T>` parameters limits reuse and undermines type safety.
- **Unclear resource lifecycles:** opening a `BufferedReader` and leaking it on error, or introducing redundant variables merely to write `try-with-resources`.

Java 9 added **private interface methods**, allowed **already-declared effectively final variables** directly inside `try-with-resources`, and extended **the diamond operator `<>` to anonymous classes** when types can be inferred cleanly. Combining these features with modern generics and wildcards lets us refactor the entire design without raw types or manual resource cleanup.

This lesson is an **integrated practice**: starting from refactoring smells, designing the improved API, running a complete Java program, verifying outputs, and examining the safety boundaries of each feature.

**Environment requirements:** JDK 17+ is recommended for modern development. Because the core syntax dates from Java 9, the primary example is also verified under `javac --release 9`. No deprecated APIs or external libraries are used.

After this lesson, you will be able to:

1. Distinguish `abstract`, `default`, `static`, and `private` methods in interfaces.
2. Centralize shared logic in a private interface helper without exposing unnecessary public API surface.
3. Design `RowParser<T>`, generic `<T>` methods, and `? extends T` / `? super T` wildcards appropriately.
4. Write `try (reader)` with effectively final variables while establishing clear resource ownership.
5. Understand reverse closing order and suppressed exceptions; avoid swallowing exceptions or reading from closed resources.
6. Verify refactorings via concrete output and regression tests rather than relying solely on compilation.

## 2. Design Before Refactoring

Legacy code needing cleanup often looks like this:

```java
// Illustrates structure needing improvement; NOT a complete file.
interface TextImporter {
    List readAll(BufferedReader in) throws IOException;
    List readDistinct(BufferedReader in) throws IOException;
}
```

Three warning signs stand out:

- `List` without a type argument is a **raw type**. Callers cannot tell whether elements are `Item`, `Order`, or `String` and risk delayed `ClassCastException`s.
- Both methods must read lines, skip blank lines, parse, and collect results. Duplicating loops across implementations easily diverges in line handling, error behavior, and deduplication.
- Parameter name `in` gives no hint as to who closes the `BufferedReader`. An interface cannot enforce ownership through parameter naming alone.

When similar `open → while(readLine) → parse → close` blocks are scattered throughout an app, refactoring aims beyond reducing line count: **it defines clear contracts for types, results, exceptions, and resource ownership**.

### Target criteria after refactoring

| Issue | Desired Outcome |
| --- | --- |
| Duplicated shared logic | One `private` helper invoked by `default` methods |
| Internal helpers leaking into API | Helper cannot be called by client or implementation code |
| Raw `List` and unsafe casts | `RowParser<T>`, `List<T>`, and `<T>` methods free of unchecked casts |
| Rigid data copying | PECS wildcards: `? extends T` source, `? super T` target |
| Leak-prone file reading | `try-with-resources` closes reader even when parsing or reading throws |
| Duplicate entries | Modes for keeping all rows or deduplicating with explicit equality semantics |
| Hard-to-verify changes | Verified output, error paths, ordering, resource closure, and zero compiler warnings |

Expected **business behavior** must remain preserved during refactoring. In this lab, lines follow the simple `code,count` shape, blank lines are skipped, and distinct mode removes rows sharing both **code and count**. This specification serves the exercise and is **not a general-purpose CSV parser**.

## 3. Refactoring Interfaces with Private Methods (Java 9)

### 3.1. Roles of interface method kinds

| Method Kind | Purpose | Part of Public API for Callers / Implementers? |
| --- | --- | --- |
| `T parse(String line);` | Abstract contract for implementations to supply | Yes; abstract interface methods are implicitly `public` |
| `default List<T> readAll(...)` | Default behavior that implementations may override | Yes; `default` methods are `public` |
| `static ...` | Utility scoped to the interface type, requiring no instance | Yes when `public static`; invoked on the interface name |
| `private List<T> collect(...)` | Concrete helper callable only inside the interface body | **No**; cannot be inherited, overridden, or called externally |
| `private static ...` | Static helper used only internally within the interface | No; does not depend on an instance |

In Java 9+, `private` interface methods must have a body and cannot combine with `abstract` or `default`. They shine when **multiple `default` methods share non-trivial logic** whose exposure as public API would create unwanted long-term compatibility obligations.

Design example:

```java
interface RowParser<T> {
    T parse(String line);

    default List<T> readAll(BufferedReader reader) throws IOException {
        return collect(reader, false);
    }

    default List<T> readDistinct(BufferedReader reader) throws IOException {
        return collect(reader, true);
    }

    private List<T> collect(BufferedReader reader, boolean distinct)
            throws IOException {
        // Shared implementation body; full version appears in the complete example.
        throw new UnsupportedOperationException("illustration only");
    }
}
```

**This is only an API sketch**, omitting imports and the real helper body; the runnable version is in Section 7. Both `default` methods expose public operations while `collect` stays an internal implementation detail.

Key rules:

- `collect` is a **private instance method**, so it can invoke `parse(line)` and use `RowParser<T>`'s type parameter `T`.
- A `private static` interface method cannot call `parse` directly (no instance receiver) and cannot reference the interface's instance-level `T` unless it declares its own type parameter.
- A private method is not an extension hook: implementations cannot override it. Anything customizable belongs in an abstract method like `parse` or a dedicated strategy parameter.
- Converting a previously published `public default` helper to `private` can break source and binary compatibility for clients. Only hide helpers that were meant to be internal or after proper deprecation/migration; **refactoring does not justify breaking public APIs**.

### 3.2. Avoid overusing private helpers

Private interface methods belong where logic **strictly supports methods of that interface**. If processing accumulates heavy dependencies, complex state, or unrelated I/O concerns, extract it into a dedicated class instead. Do not pack application service logic into interfaces merely because Java 9 allows private interface methods.

In our example, `RowParser<T>` retains **one** clear job: transforming character lines into a list of `T`. **Opening and closing the file** stays in a separate method to keep resource ownership explicit.

## 4. Designing Safe Generics: `T`, Wildcards, and PECS

### 4.1. Interface `RowParser<T>`

```java
interface RowParser<T> {
    T parse(String line);
}
```

`T` represents **one parsed row**, such as `Item`. `parse` can be implemented via a lambda or method reference whenever it remains the sole abstract method:

```java
RowParser<Item> parser = Item::fromCsvRow;
```

This is an **illustrative snippet**, assuming `Item` defines `static Item fromCsvRow(String)`. Even after adding `default` and `private` methods in the complete version, `RowParser<T>` remains a **functional interface** because it still has exactly one abstract method. In the runnable program, we use an anonymous class to demonstrate another Java 9 feature as well.

### 4.2. Generic interface vs. generic method

- `interface RowParser<T>`: `T` belongs to **each `RowParser` type** and is used across `parse`, `readAll`, and `readDistinct`.
- `static <T> List<T> load(...)`: `<T>` is scoped to **each invocation of `load`**, typically inferred by the compiler from the `RowParser<T>` argument.
- `List<T>`: list of elements of type `T`, eliminating casts when reading items.
- `List<?>`: list of an unknown type; elements read out as `Object`, and nothing except `null` can safely be added.
- Raw `List`: discards compile-time type safety; avoid in new code.

```java
// Generic signature sketch.
static <T> List<T> load(Path path, RowParser<T> parser, boolean distinct)
        throws IOException {
    // Real body opens/closes reader and invokes parser.
    throw new UnsupportedOperationException("illustration only");
}
```

**Not a standalone runnable method.** It shows how `load` works across `RowParser<Item>`, `RowParser<Customer>`, and more while returning a accurately typed list without `Object` or unchecked casts.

### 4.3. Invariance: `List<Item>` is not a `List<Object>`

Java generics are **invariant**. Even though `Item` is a subtype of `Object`, assigning `List<Item>` to `List<Object>` fails compilation:

```java
List<Item> items = new ArrayList<>();
// List<Object> objects = items;  // COMPILE ERROR: generic invariance.
```

If that assignment were legal, unrelated code could insert a `String` into `objects`, breaking the guarantee that `items` holds only `Item` instances. When **copying** between collections of narrower and wider element types, use wildcards intentionally rather than casting lists.

### 4.4. PECS: Producer Extends, Consumer Super

A copy utility supporting both `List<Item> → List<Item>` and `List<Item> → List<Object>`:

```java
static <T> void copyInto(Iterable<? extends T> source,
                         Collection<? super T> target) {
    for (T value : source) {
        target.add(value);
    }
}
```

This is a complete **method-level snippet**; place it inside a class and import `java.util.Collection` (`java.lang.Iterable` is imported automatically).

- **`source` is a producer:** yields elements of type `T` or a subtype of `T`, hence `? extends T`. You cannot assume arbitrary `T` values can be added to `source`.
- **`target` is a consumer:** accepts `T` (or subtypes of `T`) via a supertype container, hence `? super T`. Reading back from `target` guarantees only `Object`.
- Needs no `@SuppressWarnings("unchecked")` and no hazardous `(List<Object>)` casts.
- Use wildcards where they genuinely improve API flexibility. When input and output require the exact same type, plain `T` is often clearer.

### 4.5. Type erasure and equality

Generic type arguments are enforced primarily at **compile time**; you cannot rely on runtime checks like `instanceof List<Item>` because the type argument `Item` is erased at runtime. Preserve invariants through well-typed APIs and input validation.

Here, deduplication uses `LinkedHashSet<T>`. Two elements count as equal when `equals` returns `true` and `hashCode` agrees. `LinkedHashSet` preserves first-seen order. If business rules define "duplicate" solely by `code` (ignoring `count`), adjust comparison or key-extraction logic rather than **silently altering what `distinct` means**.

## 5. Resource-Closing Blocks: Java 9 `try-with-resources`

### 5.1. Why automatic closing matters

`BufferedReader` holds underlying I/O handles (file descriptors/streams). If an exception occurs mid-loop, a manual `reader.close()` at the end of a method is skipped. `try-with-resources` guarantees `close()` runs upon exiting the block, normally or via exception.

Declaring the resource inside `try` has existed since Java 7:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    // Use reader.
}
```

This is an **illustrative snippet**, assuming `path` is declared, imports are present, and exceptions are handled.

### 5.2. Java 9: reusing an already-declared variable

When a resource variable is **already declared** and is `final` or **effectively final**, Java 9 allows referencing its name directly:

```java
BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8);
try (reader) {
    // Use reader; Java closes it automatically upon block exit.
}
```

**Requirements:** `reader` must be definitely assigned, implement `AutoCloseable`, and **never be reassigned** after initialization. "Effectively final" means you don't have to write the `final` keyword, provided the variable obeys single-assignment semantics.

The following example is **invalid** because `reader` is reassigned:

```java
BufferedReader reader = Files.newBufferedReader(firstPath, UTF_8);
reader = Files.newBufferedReader(secondPath, UTF_8);
// try (reader) { ... } // COMPILE ERROR: reader is not effectively final.
```

This is an **illustrative anti-example**, not valid code. Beyond failing compilation, reassigning risks leaking the first reader without closing it. Keep each resource in its own narrow scope or variable instead of mutating references.

### 5.3. Who owns the resource?

In our main example:

- `load(Path, parser, ...)` opens the `BufferedReader` via `Files.newBufferedReader(...)`, so **`load` owns and closes it**.
- `RowParser<T>.readAll(BufferedReader)` merely **borrows** the reader to read and parse lines; it **does not close** it.
- When another caller invokes `parser.readAll(reader)` directly, that caller decides and manages the reader's lifecycle. Never silently close a resource passed by a caller who may still need it, unless the API explicitly transfers ownership.

This contract lets `RowParser<T>` work seamlessly with readers backed by files, network streams, or `StringReader` without imposing file-opening policy.

### 5.4. Resource closure and exceptions

- Resources declared in `try (a; b)` close in **reverse order**: `b`, then `a`.
- If the `try` body throws an exception and `close()` also throws, the body exception stays the **primary** exception, while the close failure is attached via `getSuppressed()`.
- If multiple `close()` calls throw, Java still attempts to close remaining resources and records suppressed exceptions per the `try-with-resources` specification.
- With an externally declared variable `try (reader)`, **the variable remains in scope** after the block if the enclosing scope permits, yet the underlying resource is closed. Never attempt to read from it afterward.
- `try-with-resources` does not handle parsing or read failures automatically: `IOException` and unchecked exceptions still propagate or require explicit handling.

Good practice: when logging I/O failures, inspect `exception.getSuppressed()` too so cleanup failures are never lost. Never catch all exceptions and return a "successful" list containing half-read partial data.

## 6. Practical Improvement: Responsibility Diagram

```text
Path (file path)
  |
  v
load(Path, RowParser<T>, distinct)        <- resource owner
  | opens Files.newBufferedReader(UTF-8)
  | try (reader)  [Java 9: effectively final variable]
  v
RowParser<T>.readAll / readDistinct       <- public default methods
  |
  v
private RowParser<T>.collect(reader, ...) <- shared code, hidden from API
  | calls parse(line)                     <- type-T customization point
  v
List<T>                                   <- strongly typed result
  |
  v
copyInto(Iterable<? extends T>,
         Collection<? super T>)           <- reusable via PECS
```

**Design boundaries:**

1. `RowParser` is not a file service; it transforms lines into results.
2. `load` manages I/O open/close lifecycles and selects all vs. distinct mode.
3. `Item` is the domain value object defining parsing and equality.
4. `copyInto` copies elements across compatible collections with zero knowledge of I/O.

A subtle pitfall when refactoring is **changing resource ownership**. If an existing method previously returned an open reader for callers to keep using, wrapping it in `try (reader)` would hand callers a closed resource. Never shift ownership without updating both contracts and tests.

## 7. Complete Java 9+ Program: Combining All Three Techniques

This is a **self-contained runnable program** with zero external dependencies. It creates a temporary file with three lines (`A,2`, `B,3`, `A,2`), loads all rows, reloads in distinct mode, and copies the two distinct objects into a `List<Object>`.

The two `A,2` lines are duplicates under `Item` equality. The temporary file is deleted in `finally`; on success, the temp path never affects stdout.

Save as **`RefactorDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class RefactorDemo {
    interface RowParser<T> {
        T parse(String line);

        default List<T> readAll(BufferedReader reader) throws IOException {
            return collect(reader, false);
        }

        default List<T> readDistinct(BufferedReader reader) throws IOException {
            return collect(reader, true);
        }

        private List<T> collect(BufferedReader reader, boolean distinct)
                throws IOException {
            Objects.requireNonNull(reader, "reader");
            List<T> result = new ArrayList<>();
            Set<T> seen = distinct ? new LinkedHashSet<>() : null;
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.trim().isEmpty()) {
                    continue;
                }
                T value = parse(line);
                if (!distinct || seen.add(value)) {
                    result.add(value);
                }
            }
            return result;
        }
    }

    static final class Item {
        final String code;
        final int count;

        Item(String code, int count) {
            this.code = code;
            this.count = count;
        }

        static Item fromCsvRow(String line) {
            String[] parts = line.split(",", -1);
            if (parts.length != 2 || parts[0].isEmpty()) {
                throw new IllegalArgumentException("Bad row: " + line);
            }
            return new Item(parts[0], Integer.parseInt(parts[1]));
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Item)) return false;
            Item item = (Item) other;
            return count == item.count && code.equals(item.code);
        }

        @Override
        public int hashCode() {
            return Objects.hash(code, count);
        }

        @Override
        public String toString() {
            return code + ":" + count;
        }
    }

    static <T> List<T> load(Path path, RowParser<T> parser, boolean distinct)
            throws IOException {
        Objects.requireNonNull(parser, "parser");
        BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8);
        try (reader) {
            return distinct ? parser.readDistinct(reader)
                    : parser.readAll(reader);
        }
    }

    static <T> void copyInto(Iterable<? extends T> source,
                             Collection<? super T> target) {
        for (T item : source) {
            target.add(item);
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("items-", ".txt");
        try {
            Files.write(file, Arrays.asList("A,2", "B,3", "A,2"),
                    StandardCharsets.UTF_8);

            RowParser<Item> parser = new RowParser<>() {
                @Override
                public Item parse(String line) {
                    return Item.fromCsvRow(line);
                }
            };

            List<Item> all = load(file, parser, false);
            List<Item> distinct = load(file, parser, true);

            List<Object> audit = new ArrayList<>();
            copyInto(distinct, audit);

            System.out.println("all=" + all);
            System.out.println("distinct=" + distinct);
            System.out.println("audit=" + audit);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

### 7.1. Compiling and running

```bash
javac --release 9 -Xlint:all RefactorDemo.java
java RefactorDemo
```

On JDK 17+, `--release 9` targets Java 9 compatibility. The program was verified with `javac --release 9 -Xlint:all` on JDK 24: **exit code 0, zero warnings**.

**Exact stdout**:

```text
all=[A:2, B:3, A:2]
distinct=[A:2, B:3]
audit=[A:2, B:3]
```

If you prefer compiling for the active JDK's default language level, `javac RefactorDemo.java` works too. In real projects, pass `--release` matching the lowest runtime you commit to support; never confuse compiler version with runtime API availability on client machines.

### 7.2. Step-by-step walkthrough

**Step 1 — Interface hides its internal helper**

`RowParser<T>` requires implementations to supply only `parse(String)`. Both `default` methods `readAll` and `readDistinct` share `private collect`. No duplicated reading loop exists across the public methods, and classes implementing `RowParser<Item>` cannot call `parser.collect(...)` because private methods are excluded from the public contract.

**Step 2 — Typed parser and Java 9 anonymous diamond**

`RowParser<Item> parser = new RowParser<>() { ... };` uses the diamond operator `<>` with an **anonymous class**. Java 9 added this support (provided the inferred type is denotable in Java). Here the compiler infers `T = Item`, avoiding redundant `new RowParser<Item>()` or raw `new RowParser()`.

When an anonymous class body isn't needed, a method reference is even shorter:

```java
RowParser<Item> parser = Item::fromCsvRow;
```

This snippet assumes placement inside `RefactorDemo`, not a second standalone program. Switching to a lambda or method reference leaves the interface's generic contract unchanged.

**Step 3 — Private method accesses `T`**

Inside `collect`, `T value = parse(line);` has exact type `Item` for our parser. In distinct mode, `LinkedHashSet<T>` enforces element equality. The `Set` is allocated only when deduplication is requested; when `distinct == false`, `!distinct` short-circuits to `true` so `seen.add` is never evaluated.

**Step 4 — Clear file ownership**

`load` takes a `Path`, opens a `UTF-8` `BufferedReader`, and wraps it in `try (reader)`. Because `reader` is assigned once, it is **effectively final**. Every exit path closes the reader, including exceptions from `readLine`, `parse`, or `Integer.parseInt`, without pushing closing responsibility into `RowParser`.

**Step 5 — PECS copying**

`List<Item> distinct` satisfies `Iterable<? extends T>`, and `List<Object> audit` satisfies `Collection<? super T>`. With `T = Item`, the compiler accepts `copyInto(distinct, audit)` without any unsafe cast from `List<Item>` to `List<Object>`.

**Step 6 — Temporary file keeps the workspace clean**

`Files.createTempFile` creates a file in the OS temporary directory. `Files.write` writes three UTF-8 lines. `finally` invokes `Files.deleteIfExists` to clean up even on error; `load` already closed the reader beforehand. Keeping the input to three lines makes output simple to verify.

### 7.3. Intentional parser limitations

`split(",", -1)` handles only simple **two-column lines without embedded commas**; it does not handle standard CSV quoting, escaping, or embedded newlines. When importing user-supplied CSV files, use a compliant CSV parser matching the specification. `fromCsvRow` also omits checks for negative counts, whitespace in codes, or length limits—enforce those per application contract.

`readDistinct` compares both `code` and `count`. `A,2` and `A,3` remain **distinct**. Never alter that rule silently just because someone wants "one row per item code" without specifying how differing counts should merge.

## 8. Why Use `try-with-resources` Instead of `finally { close(); }`?

### 8.1. Error paths

```text
load(path, parser, distinct)
  |
  | Files.newBufferedReader(...) succeeds
  v
try (reader)
  |
  +-- normal readLine -> parse -> List<T>
  |
  +-- IOException / parse error -> exit block
  |
  v
reader.close() invoked automatically
  |
  +-- if close throws: handled as suppressed exception per spec
  v
return result or propagate exception
```

`try-with-resources` proves structurally that the resource opened inside `load` is closed promptly. A hand-written `finally` block can close a resource, yet easily masks the primary exception, misses null checks, or leaks when multiple resources interact.

Because `readAll` borrows the reader, it should never close it after the loop. Having both layers close can confuse ownership and break resource types that dislike duplicate `close()` calls. Document ownership clearly in API Javadoc.

### 8.2. Two resources: reverse closing order and suppressed exceptions

Save the following standalone program as **`CloseDemo.java`**. It needs no real files and uses a simulated `AutoCloseable` resource:

```java
import java.io.IOException;

public class CloseDemo {
    static class Resource implements AutoCloseable {
        private final String name;

        Resource(String name) { this.name = name; }

        @Override
        public void close() throws IOException {
            System.out.println("close=" + name);
            if ("second".equals(name)) {
                throw new IOException("close-second");
            }
        }
    }

    public static void main(String[] args) {
        Resource first = new Resource("first");
        Resource second = new Resource("second");
        try (first; second) {
            throw new IOException("body");
        } catch (IOException ex) {
            System.out.println("primary=" + ex.getMessage());
            for (Throwable t : ex.getSuppressed()) {
                System.out.println("suppressed=" + t.getMessage());
            }
        }
    }
}
```

Commands:

```bash
javac --release 9 -Xlint:all CloseDemo.java
java CloseDemo
```

**Exact stdout verified on JDK 24:**

```text
close=second
close=first
primary=body
suppressed=close-second
```

Explanation:

1. In `try (first; second)`, Java closes `second` **before** `first`.
2. `second.close()` throws `IOException("close-second")`, yet `first.close()` still executes.
3. The primary body failure `IOException("body")` is preserved, and the close failure is attached to `ex.getSuppressed()`.
4. Logging only `ex.getMessage()` while ignoring suppressed exceptions discards evidence of secondary cleanup failures.

Because `first` and `second` are declared prior to `try` and never reassigned, `try (first; second)` exercises the Java 9 syntax. The compiler enforces effective finality statically rather than leaving it to code-review convention.

## 9. Testing Refactorings and Edge Cases

A refactoring is complete only when **preserved behavior is verified**, not merely when two duplicated loops have been collapsed into a private helper.

| Test Case | Expected Result | Bug Caught |
| --- | --- | --- |
| Three lines `A,2 / B,3 / A,2` with `all` | Preserves all three items in order | Dropped rows or scrambled ordering |
| Same input with `distinct` | Keeps `A:2, B:3` in first-seen order | Broken equality or wrong `Set` type |
| Empty input or blank lines only | Empty `List<T>` | Null returns, loop crashes, or assuming non-empty files |
| `A,2` and `A,3` | Kept distinct when equality includes `count` | Wrong deduplication rule |
| Invalid code or unparseable count | Clear exception thrown; reader still closed | Swallowed errors / partial results |
| `load` with `RowParser<Item>` | Returns `List<Item>` without raw/unchecked casts | Lost type safety |
| `copyInto(List<Item>, List<Object>)` | Copies cleanly preserving order | Overly strict signature lacking wildcards |
| Resource opened in `load` | Reader closed before method returns | Leaked file handles on error |
| Two resources in `try` | Closed in reverse order | Misunderstood lifecycle |
| Failure in both body and `close()` | Body exception is primary; close failure suppressed | Masked root cause |
| `javac --release 9 -Xlint:all` | Zero compiler warnings | Accidental post-9 APIs or raw types |

### 9.1. A short JUnit 5 example

The snippet below is a **test class for projects configured with JUnit Jupiter**, without its own `main`. Place it in the same package as `RefactorDemo` so it can access non-private nested types:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.BufferedReader;
import java.io.StringReader;
import java.util.List;
import org.junit.jupiter.api.Test;

class RefactorDemoTest {
    @Test
    void distinctKeepsFirstOccurrence() throws Exception {
        RefactorDemo.RowParser<RefactorDemo.Item> parser =
                RefactorDemo.Item::fromCsvRow;
        try (BufferedReader reader =
                     new BufferedReader(new StringReader("A,2\nB,3\nA,2\n"))) {
            List<RefactorDemo.Item> items = parser.readDistinct(reader);
            assertEquals(2, items.size());
            assertEquals("A:2", items.get(0).toString());
            assertEquals("B:3", items.get(1).toString());
        }
    }

    @Test
    void invalidNumberIsRejected() throws Exception {
        RefactorDemo.RowParser<RefactorDemo.Item> parser =
                RefactorDemo.Item::fromCsvRow;
        try (BufferedReader reader =
                     new BufferedReader(new StringReader("A,not-a-number\n"))) {
            assertThrows(NumberFormatException.class,
                    () -> parser.readAll(reader));
        }
    }
}
```

These tests verify **data contracts** rather than reaching into `collect`'s internals; private methods do not need to become public just for testing. To verify actual resource closure in `load`, pass a mock `Reader` tracking `close()` at the ownership boundary rather than testing the private helper directly.

### 9.2. Compile-time checks matter too

Many generic bugs are caught strictly at compile time: raw types, signature variance mistakes, non-effectively-final variables, and Java 9 syntax constraints. In CI, run `javac --release 9 -Xlint:all` for Java 9-targeted code, or set `--release` to your minimum supported runtime. Never rely exclusively on tests running on the newest JDK when older runtimes remain supported.

**When evolving APIs:** changes to public interface methods or type parameters can break binary/source compatibility even if your own code compiles cleanly. Always verify client projects and downstream modules, not just the library itself.

## 10. Common Mistakes

| Mistake | Why It Is Dangerous | Correct Practice |
| --- | --- | --- |
| Making a helper `default` just so other `default` methods can call it | Accidentally widens public API and allows unintended overrides | Use a `private` interface method for internal helpers |
| Thinking implementations can override a `private` interface method | Private methods are not inherited | Put extension points in abstract methods or strategies |
| Writing `private abstract` or `private default` | Illegal modifier combination | Private interface methods must have a body, never `default` or `abstract` |
| Using raw `List` | Disables type checking, risks warnings and late `ClassCastException` | Parameterize `List<T>` and declare generic methods properly |
| Casting `(List<Object>) someListOfItem` | Defeats invariance and risks heap pollution | Use `? extends T` to read and `? super T` to write |
| Trying to add `T` to `List<? extends T>` | Actual subtype of source list is unknown | Read from producers, write to matching consumers |
| Forgetting `equals`/`hashCode` when deduplicating | `Set<T>` fails to recognize domain duplicates | Define explicit equality or a key extractor |
| Writing `new RowParser()` | Raw anonymous class loses generic type safety | Use `new RowParser<>() { ... }` (Java 9+) |
| Reassigning variable before `try (reader)` | Not effectively final; rejected by compiler | Assign once or declare resource directly inside `try` |
| Closing reader in both `load` and `RowParser` | Ambiguous ownership and risk of double-close | Let the resource-opening layer close it |
| Leaking reader when `parse` throws | Leaks file handles | Enclose full usage scope inside `try-with-resources` |
| Logging only the primary exception | Drops cleanup failure details | Inspect `getSuppressed()` during diagnostics |
| Relying on default platform charset | File decoding varies across environments | Specify `StandardCharsets.UTF_8` or protocol charset |
| Treating the demo parser as full CSV | Fails on quoted fields and embedded commas | Use a spec-compliant CSV parser |
| Compiling cleanly while silently altering ordering | Refactoring breaks business expectations | Test both `all` and `distinct` and preserve ordering contracts |

## 11. Recommended Refactoring Workflow

1. **Document the current contract.** Capture input format, outputs, ordering, duplicate rules, blank-line handling, exceptions, resource ownership, and runtime version requirements.
2. **Write regression tests before editing.** Cover `all`/`distinct`, malformed lines, resource closure, and generic call sites.
3. **Separate policy from mechanism.** Make `parse` the customization point, `private collect` the shared line-processing mechanism, and `default` methods the public operations.
4. **Enforce type safety.** Replace raw `List`/`Map` types with generics and direction-aware wildcards. Enable `-Xlint:all` and resolve warnings instead of suppressing them broadly.
5. **Lock down ownership.** Whoever opens a resource closes it unless ownership transfer is explicitly documented; scope closure to a single `try-with-resources`.
6. **Apply Java 9 syntax where beneficial.** Use `private` interface helpers, `try (existingEffectivelyFinalResource)`, and anonymous diamonds only when they clarify code.
7. **Compile and test against the target release.** Here: `javac --release 9 -Xlint:all`, run both programs, and check stdout. In production, run your CI matrix against supported runtimes.
8. **Audit public API impact.** Never drop or hide methods already used by clients; when changing contracts, publish a migration guide and follow versioning rules.
9. **Review from a consumer's perspective.** Does `T` infer cleanly at call sites? Could any file remain unclosed? Did any internal helper leak into the API? Can parse errors masquerade as partial success?

## 12. Extension Exercises

**Exercise A — Adding another domain type.** Create `Customer` with `static Customer fromLine(String)` and reuse **the exact same `RowParser<T>` and `load(...)`**. If you have to copy/paste file-reading loops into the new class, the refactoring has not achieved reuse.

**Exercise B — Extracting deduplication policy.** Change the requirement so duplicates are keyed solely by item code. Redesign to accept a key extractor `Function<? super T, ? extends K>` or matching strategy, and verify first-seen ordering. Avoid warping `Item.equals` if system-wide equality relies on both fields.

**Exercise C — Expanding resources.** Suppose you read an input file while writing parse errors to an output file. Manage both resources inside one `try-with-resources`, and verify reverse closing order plus suppressed exceptions if the writer fails on close.

**Exercise D — Reading very large files.** `readAll` currently buffers the entire `List<T>` in memory. For millions of rows, design a callback/consumer or streaming API to process rows incrementally while carefully protecting **the reader's lifetime while the stream is consumed**. Never return a `Stream<T>` backed by a closed reader.

**Exercise E — Testing non-effectively-final variables.** Intentionally reassign `reader` before `try (reader)`, observe the compiler error, then fix it by introducing a separate variable and `try` block rather than suppressing diagnostics.

## 13. Self-Assessment Questions

1. Why is `private` in an interface a practical refactoring tool from Java 9 onward, compared to adding another `default` method?
2. Does `RowParser<T>` remain a functional interface when it has two `default` methods and one `private` method?
3. When copying `List<Item>` into `List<Object>`, why does direct assignment fail while `copyInto` compiles?
4. In `copyInto`, which side of PECS do the source and target correspond to?
5. How does `try (reader)` differ from `try (BufferedReader reader = ...)`, and what compiler condition must hold?
6. If `parse(line)` throws `NumberFormatException`, do you need `reader.close()` in a `catch` block?
7. In `try (first; second)`, which resource closes first, and where is a close exception stored if the body already threw?
8. Why does `LinkedHashSet<Item>` deduplicate `A,2` while keeping `A,3` distinct?
9. What should you change to support CSV files with quoted commas inside fields?
10. Why must you test runtime behavior and public API contracts beyond checking that `javac` succeeds?

**Short answers:** (1) Keeps helpers internal and avoids expanding the public API; (2) yes, only one abstract method (`parse`) exists; (3) generics are invariant, whereas wildcards let us read from subtypes and write to supertypes; (4) source uses `extends`, target uses `super`; (5) Java 9 lets you pass an existing `final` or effectively final variable; (6) no, `try-with-resources` closes the reader; (7) `second` then `first`, with the close exception recorded as suppressed when a primary exception exists; (8) equality compares both `code` and `count`; (9) adopt a spec-compliant CSV parser; (10) refactoring also impacts runtime logic, compatibility, and resource ownership.

## 14. Official Documentation (Currently Supported APIs)

- [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): Java 9 language updates including private interface methods, anonymous-class diamond, and `try-with-resources` with effectively final variables.
- [Java Language Specification SE 25 — Interface Method Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4): interface method rules (`private`/`default`/`static`).
- [Java Language Specification SE 25 — The try Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20): resource specifications, closing order, exceptions, and suppression.
- [Java Language Specification SE 25 — Type Arguments and Generics](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): parameterized types and type-checking rules.
- [Oracle Java SE 25 API — AutoCloseable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html).
- [Oracle Java SE 25 API — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html).
- [Oracle Java SE 25 API — LinkedHashSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashSet.html).

**Conclusion:** Successful refactoring is more than "fewer lines of code". Good design separates **an interface's public contract**, **generic types and read/write variance**, and **resource ownership**. Private interface helpers, PECS wildcards, and Java 9 `try-with-resources` sharpen these three boundaries while keeping code easy to test on modern JDKs.