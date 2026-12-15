# Java 10: Distinguishing Features Originating in Java 10 from Extensions in Later Releases

## Learning Objectives

After this lesson, you will be able to identify whether a piece of code uses **a capability introduced in Java 10**, **a capability that appeared before Java 10**, or **a capability added in newer Java releases**. The focus is on knowledge that remains useful when writing and maintaining modern Java: local variable type inference, unmodifiable collection APIs, `Optional`, and how they relate to syntax and APIs that evolved later.

**Key principle:** A syntax appearing in a project using JDK 17, 21, or newer does not mean that syntax originated in Java 17/21. Conversely, Java 10 having `var` does **not** mean Java 10 already supported every usage of `var` available today.

## 1. How to Determine a Feature's “Origin”

Distinguish three concepts:

1. **Introduced in which version:** the first Java version that provided the corresponding feature/API. Example: local variable type inference with `var` is Java 10.
2. **Extended in which version:** a later release that permitted additional usage contexts or provided a new API addressing a similar problem. Example: `var` in lambda parameters is Java 11; `Stream.toList()` is Java 16.
3. **Standardized in which version:** a language feature that started in preview may only become a standard feature in a later release. Example: `switch` expressions became standard in Java 14; pattern matching for `switch` became standard in Java 21.

When discussing code suitable for long-term use, this lesson uses **standard feature milestones (requiring no `--enable-preview`)** and stable APIs. To verify whether a feature is usable at a target Java level, compile with `javac --release <version>`; merely checking your IDE or running JDK version is not sufficient.

## 2. Version Map: Before Java 10, Java 10, and Later Extensions

| Version | Points still useful today | Conclusion on origin |
|---|---|---|
| **Java 8** | Lambdas, method references, Stream API, `Optional` | Existed **before** Java 10; Java 10 did not invent lambdas/Streams/Optional. |
| **Java 9** | `List.of` / `Set.of` / `Map.of`, Java Platform Module System, `Optional.stream()` | `of(...)` collection factories and the module system did not originate in Java 10. |
| **Java 10** | `var` for **local variables with an initializer**; `List.copyOf` / `Set.copyOf` / `Map.copyOf`; `Collectors.toUnmodifiableList/Set/Map`; argumentless `Optional.orElseThrow()` | These are the Java 10 milestones to recognize in application code. |
| **Java 11** | `var` in lambda parameter declarations; `String.isBlank()`, `strip()`, `lines()`; `Files.readString()` | Extended `var` usage and added APIs; not original Java 10 content. |
| **Java 14** | `switch` expressions with `case ... ->` and `yield` | Value-returning `switch` syntax only became standard in Java 14. |
| **Java 15** | Text blocks `"""..."""` | Multi-line string literals are not a Java 10 feature. |
| **Java 16** | `record`, pattern matching for `instanceof`; `Stream.toList()` | These are new features/APIs, not implicit Java 10 changes. |
| **Java 17** | `sealed` classes/interfaces | Restricting permitted subtypes is a Java 17 milestone. |
| **Java 21** | Pattern matching for `switch`; record patterns | `var` can be combined with record patterns; this combination requires Java 21. |
| **Java 22** | Unnamed variables and unnamed patterns using `_` | Using `_` to ignore values is a distinct feature from Java 10's `var`. |

This table lists only **finalized** milestones relevant to reading modern Java. It does not imply Java 10 had only these changes: Java 10 also included JVM, GC, CDS, and versioning improvements, though those belong to operations/runtime rather than `var` syntax.

## 3. Capabilities That Truly Originated in Java 10

### 3.1. `var`: Compile-Time Local Variable Type Inference (JEP 286)

Java 10 lets you write:

```java
var count = 3;                 // inferred type is int
var title = "Java";            // inferred type is String
var names = List.of("Lan");    // inferred type is List<String>
```

This is an **illustrative snippet to be placed inside a method** with `import java.util.List;`, not a standalone program.

The compiler infers a **static type** from the initialization expression. After compilation, `var` does not create a “dynamic” type that can change arbitrarily. For example, `count` remains `int`; assigning a string to `count` is rejected at compile time.

In Java 10, `var` can be used for:
- Local variables with an initializer inside a method/block;
- Variables declared in the initializer section of a `for` loop;
- Iteration variables in an enhanced `for` loop;
- Local resource variables in `try-with-resources` when given a suitable initializer.

`var` is **not a general data type you can use anywhere**. You cannot use it as a field type, a method return type, or a regular method parameter type. Declaring `var` without an initializer, initializing directly with `null` alone, or using a standalone lambda without a target type is also invalid.

Examples of two limits (intentionally **uncompilable**, to recognize errors):

```java
var unknown = null;       // Cannot infer type from null
var number = 10;
number = "ten";           // number is int, cannot assign String
```

**When should you use `var`?** When the type is obvious from the right-hand side and the variable name conveys its meaning clearly, such as `var users = userRepository.findActiveUsers();` if readers already understand the API. With complex expressions, hard-to-read generics, or when the type carries important design meaning, an explicit declaration such as `List<User> users = ...` is often clearer. `var` only reduces repetitive syntax; it does not replace good type design.

**Generic inference pitfall:** `var items = new ArrayList<>();` typically yields `ArrayList<Object>` without a clear target context; if you intend to hold strings, use `var items = new ArrayList<String>();` or `List<String> items = new ArrayList<>();`. Type inference still relies on the actual expression, not the programmer's unspoken intent.

### 3.2. APIs for Creating Unmodifiable Collections

Java 9 already had `List.of(...)`, `Set.of(...)`, and `Map.of(...)`. **Java 10 added APIs that accept existing data**:

- `List.copyOf(Collection)`: creates an unmodifiable list from a collection;
- `Set.copyOf(Collection)`: creates an unmodifiable set from a collection;
- `Map.copyOf(Map)`: creates an unmodifiable map from a map;
- `Collectors.toUnmodifiableList()`, `toUnmodifiableSet()`, `toUnmodifiableMap()`: collect Stream elements into an unmodifiable collection.

Distinguish two scenarios:

- **Creating from directly supplied elements:** `List.of("A", "B")` — **Java 9**.
- **Creating from an existing collection:** `List.copyOf(existingList)` — **Java 10**.

`copyOf` produces a result that does not reflect subsequent **structural changes to the source collection**; when the input is already an unmodifiable collection of the appropriate kind, the implementation may reuse the instance. Do not rely on `==` to check whether it “copied” into a new object.

**An unmodifiable collection does not mean deep immutability.** If elements are objects with mutable state, changes inside those elements can still be observed. These factories also reject `null` in element/key/value positions; with the `toUnmodifiableMap` Stream collector, duplicate keys also require handling via the appropriate overload.

### 3.3. Argumentless `Optional.orElseThrow()`

`Optional` appeared in Java 8. Java 10 added the `orElseThrow()` overload **with no supplier argument**. When a value is present, the method returns it; when empty, it throws `NoSuchElementException`.

```java
var value = Optional.of("ready").orElseThrow();  // "ready"
```

This illustrative snippet requires `import java.util.Optional;` and belongs inside a method body. Distinguish this overload from `orElseThrow(Supplier<? extends X>)`, which existed since Java 8; passing a supplier lets you throw a custom exception.

### 3.4. Java 10 JVM/Runtime Milestones

Java 10 also included JEP 307 (**Parallel Full GC for G1**), JEP 310 (**Application Class-Data Sharing**), JEP 312 (**Thread-Local Handshakes**), and JEP 322 (**Time-Based Release Versioning**). They help explain JVM optimization history and JDK versioning, but they do not introduce new Java syntax. Configuring GC, CDS, and performance analysis must rely on the documentation of the **currently deployed JDK**, as implementations continued to evolve in later releases; do not blindly apply 2018 operational flags to a modern JVM.

## 4. Runnable Example: Using Only Capabilities from Java 10 or Earlier

Save as **`Origin10.java`**. The code uses Java 10's `var` and `copyOf`/`toUnmodifiableList`/`orElseThrow()`, along with `List.of` from Java 9.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

public class Origin10 {
    public static void main(String[] args) {
        var mutableNames = new ArrayList<>(List.of("Lan", "Minh", "An"));
        var snapshot = List.copyOf(mutableNames);

        // Mutate the source list after creating the snapshot.
        mutableNames.add("Hoa");

        var upper = snapshot.stream()
                .map(String::toUpperCase)
                .collect(Collectors.toUnmodifiableList());

        var selected = Optional.of("Lan").orElseThrow();

        for (var name : snapshot) {
            if (name.length() == 2) {
                System.out.println("short=" + name);
            }
        }

        System.out.println("mutable=" + mutableNames);
        System.out.println("snapshot=" + snapshot);
        System.out.println("upper=" + upper);
        System.out.println("selected=" + selected);
    }
}
```

Compile with a modern JDK supporting target release 10, then run:

```bash
javac --release 10 Origin10.java
java Origin10
```

Standard output:

```text
short=An
mutable=[Lan, Minh, An, Hoa]
snapshot=[Lan, Minh, An]
upper=[LAN, MINH, AN]
selected=Lan
```

Explanation: `mutableNames` gained `"Hoa"` while `snapshot` did not change structure; `upper` is an unmodifiable list; all `var` variables carry concrete static types. There are no `record`s, `switch` expressions, or pattern matching from later Java versions in this example.

## 5. Features That Look “Related” But Were Only Added After Java 10

### 5.1. Java 11: `var` in Lambda Parameters (JEP 323)

`var` in Java 10 applied to local variables. Only in Java 11 was it permitted in the parameter list of **lambdas with a target type**. This syntax is especially helpful when attaching annotations to lambda parameters while keeping parameter declarations uniform.

Save as **`LambdaVar11.java`**:

```java
import java.util.function.BiFunction;

public class LambdaVar11 {
    public static void main(String[] args) {
        BiFunction<String, String, String> join =
                (var left, var right) -> left + "-" + right;

        System.out.println(join.apply("Java", "11"));
    }
}
```

```bash
javac --release 11 LambdaVar11.java
java LambdaVar11
```

```text
Java-11
```

The types of `left` and `right` are still determined by `BiFunction<String, String, String>`. Within a single lambda parameter list, if `var` is used then **all** parameters must use `var`; you cannot mix `(var x, y)` or `(var x, String y)`. This code is **not** valid with `--release 10`.

### 5.2. Java 14–21: New Expression Syntaxes and Pattern Matching

Milestones easily confused with `var`'s “type inference” ability:

- **Java 14:** `switch` expressions became standard, allowing direct assignment to a variable and using `case ... ->`. **Assigning** the result to a `var` variable combines two features with **different origins** (Java 10 + Java 14).
- **Java 16:** `record` provides a concise data class declaration; `instanceof String s` both tests the type and binds the pattern variable `s`. This is not an extension of the original `var`.
- **Java 17:** `sealed interface/class` restricts which classes may implement/extend a type.
- **Java 21:** pattern matching in `switch` and record patterns became standard. Forms like `case Success(var code)` are **record patterns**, not syntax available merely because Java 10 introduced `var`.
- **Java 22:** `_` to represent an unused variable/pattern is a new feature, completely distinct from `var`.

The following combined example requires **Java 21+** and must never be labeled a “Java 10 example.”

Save as **`Modern21.java`**:

```java
sealed interface Message permits Success, Failure {}

record Success(int code) implements Message {}
record Failure(String reason) implements Message {}

public class Modern21 {
    public static void main(String[] args) {
        var status = 200;                       // var: Java 10
        var label = switch (status) {           // switch expression: Java 14
            case 200 -> "OK";
            default -> "OTHER";
        };

        Object raw = "Java";
        if (raw instanceof String s) {         // pattern instanceof: Java 16
            System.out.println("length=" + s.length());
        }

        Message msg = new Success(7);          // sealed + record: Java 17/16
        String text = switch (msg) {           // pattern switch: Java 21
            case Success(var code) -> "success=" + code;
            case Failure(var reason) -> "failure=" + reason;
        };

        System.out.println("status=" + label);
        System.out.println(text);
    }
}
```

```bash
javac --release 21 Modern21.java
java Modern21
```

```text
length=4
status=OK
success=7
```

Notice how **a single program** uses language features with different starting milestones. The minimum Java version of the **entire program** is the highest among all features it uses—here, Java 21.

### 5.3. Java 16: `Stream.toList()` Is Not a Java 10 API

For Streams, Java 10 provides:

```java
var result = stream.collect(Collectors.toUnmodifiableList());
```

This illustrative snippet assumes an appropriate `stream` variable and `import java.util.stream.Collectors;`.

Starting in **Java 16**, you can use:

```java
var result = stream.toList();
```

Both can produce an unmodifiable list, yet they **did not appear in the same release** and their API contract characteristics should not be assumed identical (especially regarding `null` handling or implementation properties). If code must remain compatible with Java 10, `Stream.toList()` is not a valid choice; use the collector supported in Java 10 or another suitable alternative.

### 5.4. Distinguishing “Short Syntax” from “Same-Origin Features”

Correct mental model:

| Code snippet | Constituent features | Minimum Java |
|---|---|---|
| `var n = 10;` | Local-variable type inference | **10** |
| `var xs = List.of("a");` | `var` (10) + `List.of` (9) | **10** |
| `List.copyOf(existing);` | Copy factory | **10** |
| `stream.collect(Collectors.toUnmodifiableList())` | Unmodifiable collector | **10** |
| `(var x, var y) -> x + y` | `var` lambda parameter syntax | **11** |
| `var name = switch (code) { case 1 -> "one"; default -> "other"; };` | `var` (10) + `switch` expression (14) | **14** |
| `obj instanceof String s` | Type pattern for `instanceof` | **16** |
| `stream.toList()` | Stream terminal operation | **16** |
| `record Point(int x, int y) {}` | Record class | **16** |
| `sealed interface Shape permits Circle {}` | Sealed types (requires valid `Circle` definition) | **17** |
| `case Success(var code) -> ...` | Record pattern in pattern switch | **21** |

Cells containing `stream`, `existing`, `code`, or `obj` are **syntax fragments for classification** and need enclosing declarations to compile standalone. The minimum version in the table reflects the listed syntax/API, excluding surrounding code.

## 6. Common Misconceptions and Corrections

1. **“Java 10 created all of lambdas/Streams/Optional.”** False: those three groups started in Java 8; Java 10 only added related APIs such as unmodifiable collectors and an `Optional` overload.
2. **“`List.of` is from Java 10.”** False: `List.of` is from Java 9; `List.copyOf` is from Java 10.
3. **“`var` is a dynamic type like in some scripting languages.”** False: variable types are determined at compile time and remain statically checked by Java.
4. **“Having `var` means omitting the type is valid everywhere.”** False: Java 10 restricts it to appropriate local variables; lambda parameter syntax was extended in Java 11.
5. **“`var` can be initialized with `null` without extra information.”** False: there is not enough information to infer a type.
6. **“Collections created via `copyOf` always have a new object identity.”** False: the result may reuse a suitable unmodifiable object; rely only on the API contract.
7. **“If a collection is unmodifiable, all objects inside are immutable.”** False: `copyOf` does not perform a deep copy.
8. **“`Collectors.toUnmodifiableList()` and `Stream.toList()` were both introduced in Java 10.”** False: Java 10 and Java 16, respectively.
9. **“`case Success(var code)` works on Java 10 because it uses `var`.”** False: that is a record pattern inside pattern-matching `switch`, finalized in Java 21.
10. **“Running an application on a new JDK means the features originated in that JDK.”** False: distinguish the release a feature appeared in, the compilation target release, and the actual runtime version.

## 7. How to Verify Compatibility Yourself

Use a modern JDK supporting the corresponding `--release` targets and test each file independently:

```bash
javac --release 10 Origin10.java
java Origin10

javac --release 11 LambdaVar11.java
java LambdaVar11

javac --release 21 Modern21.java
java Modern21
```

- `--release N` instructs the compiler to check language syntax and standard library APIs corresponding to **Java N**, while emitting compatible bytecode. It catches accidental use of APIs from a later Java release.
- This flag does **not** turn an older JVM into a newer one, nor does it prove all external library dependencies are compatible. Deployment still requires checking your actual runtime, dependencies, build tools, and test suite.
- Try changing `--release 11` for `LambdaVar11.java` to `--release 10` to observe that `var` in lambda parameters is rejected by Java 10. Likewise, `Modern21.java` requires at least Java 21 because it uses pattern `switch`/record patterns finalized in that release.
- When reading API docs, the **Since** field is a reliable indicator of when an API appeared. When checking language syntax, consult the **Java Language Changes** table or JEPs and clearly distinguish **preview** from **standard**.

## 8. Self-Check Questions

1. What Java version is `var score = 42;`? **Java 10** — local variable, static type inference to `int`.
2. In `var people = List.of("A", "B");`, did both features originate in Java 10? **No** — `List.of` is Java 9, `var` is Java 10; the whole expression requires Java 10 or later.
3. Which Java version first supported `(var left, var right) -> left + right` in a lambda with a suitable target type? **Java 11**.
4. Which version introduced argumentless `Optional.of(value).orElseThrow()`? **Java 10**.
5. Does `names.stream().toList()` compile with `--release 10`? **No** — this method was introduced in **Java 16**.
6. Can `var result = switch (code) { ... };` be labeled “Java 10”? **No** — if using a standard `switch` expression, it requires at least **Java 14**.
7. Does `case Point(var x, var y) -> ...` in a pattern `switch` belong to Java 10? **No** — record patterns and pattern `switch` became standard in **Java 21**.
8. Does `List.copyOf(mutable)` protect against mutating fields of element objects? **No** — it does not deep-copy elements.

## 9. Official Reference Documentation

- [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html): appearance table for `var`, lambda `var`, `switch`, records, patterns, and sealed types.
- [Oracle — JDK 10 Release Notes](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): Java 10 additions to `Optional`, collection factories/collectors, and JVM improvements.
- [Oracle — `List` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html): shows `Since: 9` for `of`, `Since: 10` for `copyOf`, and the unmodifiable contract.
- [Oracle — `Stream` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html): shows `Since: 16` for `toList()`.
- [OpenJDK — JEP 286](https://openjdk.org/jeps/286): local-variable type inference in Java 10.
- [OpenJDK — JEP 323](https://openjdk.org/jeps/323): extending `var` to lambda parameters in Java 11.
- [Oracle — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-summary.html): summary of newer language milestones.

**Takeaway:** Java 10 provided `var` **for local variables**, the `copyOf` methods, the `toUnmodifiable...` collectors, and argumentless `Optional.orElseThrow()`. Capabilities such as `var` in lambdas, `switch` expressions, `record`s, pattern matching, and `Stream.toList()` must be attributed to their **post-Java 10 release milestones**.