# The Role of Java 10 in the Modern Java Language and Libraries

## 1. What Did Java 10 Leave for Java Today?

Java 10 was released in March 2018 as part of the six-month feature release cadence. Java 10 is not a Long-Term Support (LTS) release; when building real-world applications, choose a JDK distribution that is currently vendor-supported and meets your project requirements. However, the useful improvements introduced in Java 10 remain in modern Java and are commonly used in Java 17, 21, 25, or newer code.

Key point to understand: **Java 10's role was to introduce several capabilities into the language, the standard library, and the versioning scheme; it does not mean you must run applications on JDK 10 today**.

| Capability introduced in Java 10 | Lasting value |
| --- | --- |
| Local variable type inference with `var` (JEP 286) | Reduces repetition of type names in short, clear declarations while still preserving compile-time type checking. |
| `List.copyOf`, `Set.copyOf`, `Map.copyOf` | Creates structurally unmodifiable collection copies from existing data; useful at API and configuration boundaries. |
| `Collectors.toUnmodifiableList/Set/Map` | Terminates a Stream pipeline with an unmodifiable collection. |
| Argumentless `Optional.orElseThrow()` | Extracts a required value from an `Optional`, or throws `NoSuchElementException` when no value is present. |
| Time-based release versioning convention (JEP 322) | Explains version numbers and helps when choosing a maintained JDK distribution. |

The scope of this lesson covers knowledge that **still has practical value**. Some similar APIs were introduced before Java 10, such as `List.of`/`Set.of`/`Map.of` (Java 9), or after Java 10, such as `Stream.toList()` (Java 16). Distinguish their origins to understand the API history accurately.

## 2. `var`: Local Type Inference, Still Statically Typed Java

### 2.1 Mechanism

Before Java 10, we often repeated the type name on both the left-hand and right-hand sides:

~~~java
Map<String, List<Integer>> groups = new HashMap<String, List<Integer>>();
~~~

Starting in Java 10, you can write (for example, declared inside a method):

~~~java
var groups = new HashMap<String, List<Integer>>();
~~~

**The compiler** infers the type of `groups` as `HashMap<String, List<Integer>>` right at the declaration. From then on, Java continues strict type checking just as if you had written the type name explicitly. `var` does not create a dynamically typed variable, is not equivalent to `var` in JavaScript, and does not allow the type to change based on later assignments.

~~~java
var count = 10;          // inferred as int
count = 20;              // valid
// count = "twenty";     // compile error: String cannot be assigned to int

var name = "Java";       // inferred as String
name = null;             // valid for the type, though NullPointerException risk must be considered
// var unknown = null;   // error: cannot infer type from null alone
~~~

`var` is a **reserved type name** for valid syntactic positions, not a general keyword that can replace every type name.

### 2.2 Where Can `var` Be Used?

You can use `var` for local variables with an initializer, variables in a traditional `for` loop, elements in a `for-each` loop, and resources declared in `try-with-resources`:

~~~java
var values = List.of("A", "B");  // List.of was introduced in Java 9

for (var index = 0; index < values.size(); index++) {
    System.out.println(values.get(index));
}

for (var value : values) {
    System.out.println(value);
}

try (var reader = java.nio.file.Files.newBufferedReader(
        java.nio.file.Path.of("input.txt"))) {
    System.out.println(reader.readLine());
}
~~~

This is a **syntax example placed inside a method body**. The `try` block requires an `input.txt` file to exist at runtime; it only illustrates the scope where `var` can be used, not a standalone runnable program.

Positions where `var` **cannot be used** include class fields, regular method parameters, method return types, declarations without an initializer, initializers that are just `null`, or lambdas without a target type:

~~~java
// The following declarations are intentionally INVALID to illustrate the limits:
// private var id = 1;                 // field: not allowed
// public var find() { return 1; }     // return type: not allowed
// void process(var input) {}          // method parameter: not allowed
// var item;                           // missing initializer
// var item = null;                    // not enough information to infer type
// var fn = x -> x + 1;                // lambda lacks target type
~~~

In Java 11, `var` also became supported in parameters of **implicitly typed lambda expressions** (JEP 323), but that is a Java 11 change, not Java 10. For instance, `(var a, var b) -> a + b` only makes sense when the lambda expression is placed in a context with an appropriate functional interface type.

### 2.3 Usage Rules for Readable Code

- Use `var` when the right-hand side makes the type obvious: `var names = new ArrayList<String>();`, `var input = Files.newBufferedReader(path);`.
- Use an explicit type when the type is important information for reading the code: `List<String> names = loadNames();` can be clearer than `var names = loadNames();` if you do not already know what the method returns.
- Do not let `var` obscure an overly concrete type: `var items = new ArrayList<String>();` infers `ArrayList<String>`, whereas `List<String> items = new ArrayList<>();` clearly communicates the intent to program to an interface.
- Only use the diamond operator `<>` when the context supplies enough type information. `var items = new ArrayList<>();` typically infers `ArrayList<Object>`, **not** `ArrayList<String>` as the author might intend.
- Pay attention to literal types: `var total = 1;` is `int`, whereas `var total = 1L;` is `long`. Choose the type intentionally when arithmetic requires a specific bit width.

Practical rule: **prioritize clarity at the declaration site over saving a few characters**.

## 3. Unmodifiable Collection Copies: `copyOf`

### 3.1 Three Factory Methods Introduced in Java 10

- `List.copyOf(Collection<? extends E>)` returns a `List<E>` that does not allow adding, removing, or replacing elements.
- `Set.copyOf(Collection<? extends E>)` returns an unmodifiable `Set<E>` with no duplicate elements.
- `Map.copyOf(Map<? extends K, ? extends V>)` returns a `Map<K,V>` that does not allow adding, removing, or modifying key/value mappings.

Common points: the input collection/map must not be `null` and **must not contain `null` elements**; for `Map`, neither keys nor values may be `null`. Violating this typically throws `NullPointerException`. The result is structurally unmodifiable; operations such as `add`, `remove`, or `put` are rejected, typically with `UnsupportedOperationException`.

Example:

~~~java
List<String> mutable = new ArrayList<>(List.of("red", "blue"));
List<String> snapshot = List.copyOf(mutable);
mutable.add("green");

// mutable:  [red, blue, green]
// snapshot: [red, blue]
// snapshot.add("yellow"); // UnsupportedOperationException
~~~

`List.copyOf` preserves the iteration order of the input collection. `Set.copyOf` eliminates duplicates according to `Set` rules; if multiple elements are considered equal, which representative element is kept is unspecified. **Do not rely on the iteration order** of `Set.copyOf` or `Map.copyOf` because the API makes no ordering guarantee.

### 3.2 Key Difference: Copy vs. View

`Collections.unmodifiableList(source)` creates a **read-only view** over the source list. If the source changes through another reference, the view reflects those changes as well. By contrast, `List.copyOf(source)` creates a snapshot of the elements at the time of the call, so subsequent structural modifications to the source list do not appear in the snapshot.

~~~java
// Example inside a method body:
var source = new ArrayList<>(List.of("A"));
var view = Collections.unmodifiableList(source);
var snapshot = List.copyOf(source);
source.add("B");

System.out.println(view);      // [A, B]
System.out.println(snapshot);  // [A]
~~~

One detail to remember: **an unmodifiable collection does not mean deep immutability**. If the elements are mutable objects, both the source and the snapshot can still reference the same object whose internal state has changed. Prefer immutable elements, appropriate defensive copies, or immutable data models when end-to-end immutability is needed.

Do not check `source == snapshot` to determine whether copying occurred: implementations are permitted to reuse an already unmodifiable collection. The API contract guarantees structural unmodifiability and the required independence from a mutable source, not that a brand-new object is always allocated.

### 3.3 When to Apply It

- Returning a collection from a public API without letting callers directly mutate internal data.
- Freezing sets of permissions, catalogs, or configurations after reading/validating the data.
- Passing a snapshot of input items between layers to avoid side effects if the original list continues to be modified.
- Creating shared values that are read frequently and updated rarely, with elements that have appropriate semantics.

Conversely, if a list needs frequent additions/removals, keep a mutable `ArrayList`, `HashSet`, or `HashMap` for that processing, and take a snapshot at an appropriate boundary.

## 4. Collecting Stream Results into Unmodifiable Collections

Java 10 added the following to `java.util.stream.Collectors`:

| Collector | Result | Notes |
| --- | --- | --- |
| `Collectors.toUnmodifiableList()` | Unmodifiable `List`, preserving encounter order if the Stream is ordered. | Rejects `null`. |
| `Collectors.toUnmodifiableSet()` | Unmodifiable `Set`. | Rejects `null`, deduplicates elements, does not guarantee iteration order. |
| `Collectors.toUnmodifiableMap(keyMapper, valueMapper)` | Unmodifiable `Map`. | Rejects `null` keys/values; duplicate keys throw `IllegalStateException`. |
| `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` | Unmodifiable `Map` that explicitly handles duplicate keys. | The merge function must fit the data semantics; the final result contains no `null`. |

Example aggregating string frequencies, handling duplicate keys with `Integer::sum`:

~~~java
var counts = List.of("A", "B", "A").stream()
        .collect(Collectors.toUnmodifiableMap(
                value -> value,
                value -> 1,
                Integer::sum));
// counts.get("A") == 2; counts.get("B") == 1
~~~

If `Integer::sum` is omitted, input containing two `"A"` elements causes the two-argument overload to throw `IllegalStateException`. Never assume `toMap` or `toUnmodifiableMap` automatically picks a winner when keys collide.

Distinguish easily confused APIs:

- `Collectors.toList()` **makes no guarantee** about whether the result is mutable or unmodifiable; if you need guaranteed unmodifiability, use `toUnmodifiableList()`.
- `Stream.toList()` was added later, in **Java 16**: it directly returns an unmodifiable list, but differs in `null` handling compared to `Collectors.toUnmodifiableList()`. Do not swap the two APIs mechanically when the data stream may contain `null`.
- `List.of(...)` (Java 9) fits when elements are known at creation time; `List.copyOf(existing)` (Java 10) fits when you already have a collection; `collect(toUnmodifiableList())` fits at the end of a Stream pipeline.

## 5. Argumentless `Optional.orElseThrow()`

`Optional<T>` represents the presence or absence of a value. Since Java 10, you can call `optional.orElseThrow()` directly:

~~~java
var first = List.of("java", "api").stream()
        .filter("api"::equals)
        .findFirst()
        .orElseThrow();
// first == "api"
~~~

If the `Optional` is empty, the method throws `NoSuchElementException`. This fits when the application **strictly requires a value to be present** and its absence is an exceptional condition. If a missing value is valid, use `map`/`flatMap`, `ifPresent`, `orElse`, or `orElseGet` according to your business logic instead of throwing an unnecessary exception.

When you need an exception with a business-specific message, use the overload that takes a supplier:

~~~java
// Illustrative snippet inside a method body:
String role = Optional.ofNullable(config.get("role"))
        .orElseThrow(() -> new IllegalArgumentException("Missing role"));
~~~

Here `config` is assumed to be an already declared `Map<String, String>`. The supplier overload existed before Java 10; **what Java 10 added is the argumentless `orElseThrow()`**. It is also a name that expresses intent more clearly than `Optional.get()` when a value must be retrieved.

## 6. Combined Hands-On Example — Runs on Java 10 and Later

Create the following **`Java10RoleDemo.java`** file. The program uses only language features and APIs available in Java 10 (along with a few basic APIs introduced earlier), so it can be compiled and run on any modern JDK.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public class Java10RoleDemo {
    public static void main(String[] args) {
        var mutable = new ArrayList<>(List.of("java", "api", "java"));
        var snapshot = List.copyOf(mutable);

        mutable.add("new"); // does not modify snapshot
        System.out.println("Snapshot: " + snapshot);

        var frequencies = snapshot.stream()
                .collect(Collectors.toUnmodifiableMap(
                        word -> word,
                        word -> 1,
                        Integer::sum));
        System.out.println("Java count: " + frequencies.get("java"));

        var unique = Set.copyOf(snapshot);
        System.out.println("Unique count: " + unique.size());

        var selected = snapshot.stream()
                .filter("api"::equals)
                .findFirst()
                .orElseThrow();
        System.out.println("Selected: " + selected);
    }
}
~~~

Compile and run from the directory containing the file using JDK 10+:

~~~bash
javac Java10RoleDemo.java
java Java10RoleDemo
~~~

Standard output, independent of `Set` or `Map` iteration order:

~~~text
Snapshot: [java, api, java]
Java count: 2
Unique count: 2
Selected: api
~~~

Step-by-step explanation:

1. `var` infers local variable types without losing compile-time type checking.
2. `List.copyOf` preserves a three-element snapshot, even after `"new"` is added to `mutable`.
3. `Collectors.toUnmodifiableMap` builds an unmodifiable frequency map; `Integer::sum` handles `"java"` appearing twice.
4. `Set.copyOf` removes duplicates, so the unique element count is 2.
5. `findFirst().orElseThrow()` retrieves `"api"`, or throws an exception if it is not found.

If you need to produce bytecode compatible with a Java 10 environment from a newer JDK, you can use `javac --release 10 Java10RoleDemo.java` **when the `javac` version in use supports target `10`**. The `--release` option checks both the APIs and language level of the target release; merely using `var` syntax in an IDE is not enough to prove the whole application is Java 10 compatible if other libraries require a newer JDK.

## 7. Java 10 and Versioning in Practice

JEP 322 aligned the version scheme with the time-based release model. A JDK version string can be represented as `FEATURE.INTERIM.UPDATE.PATCH` (trailing zero components are not necessarily printed). In terms of meaning: `21` is a feature release level; `21.0.2` indicates an update on the 21 feature branch.

When a program genuinely needs to inspect the running environment's version, use the structured API instead of manually splitting the `java.version` string:

~~~java
int runningFeature = Runtime.version().feature();
System.out.println("Running feature version: " + runningFeature);
~~~

This snippet is placed inside a method; the output depends on the running JDK, so there is no single fixed stdout line across all machines.

In real-world projects:

1. **Choose a supported JDK receiving security updates** from your vendor rather than staying on an outdated Java 10 build just because a lesson discusses Java 10.
2. **Separate runtime version, source version, and compile target**: a project built with a newer JDK may need an appropriate `--release` flag if it must run on an older platform; also verify the version requirements of dependencies.
3. **Distinguish feature origins**: Java 10 introduced `var` for local variables and the factories/collectors above; Java 9 introduced `List.of` and the module system; Java 11 extended `var` syntax to lambdas; Java 16 added `Stream.toList()`.
4. **Prefer reading the target JDK's Javadoc** when evaluating API behavior and compatibility requirements instead of guessing from method names.

Thus, the widely used legacy of Java 10 is **cleaner code, safer data handling at collection boundaries, and an accurate understanding of the JDK version lifecycle**.

## 8. Common Mistakes and Misconceptions

| Misconception/mistake | Accurate understanding and handling |
| --- | --- |
| “`var` can change type at runtime.” | The type is inferred at compile time and remains fixed; only values compatible with that type can be assigned. |
| “`var` works for all fields, parameters, and return types.” | Java 10 only supports local positions per language rules; `var` does not replace all type declarations. |
| “`var list = new ArrayList<>()` is definitely a `List<String>`.” | Without context specifying `String`, the inferred type is usually `ArrayList<Object>`; write generic type arguments explicitly. |
| “`List.copyOf` performs a deep copy and makes every element immutable.” | It prevents structural modification of the collection, not deep-copying internal objects. |
| “`Collections.unmodifiableList` is always a snapshot.” | It is typically a view reflecting changes to the source collection; use `List.copyOf` when you need a snapshot. |
| “The `copyOf` methods accept `null`.” | These factory methods reject `null` inputs/elements (or keys/values); sanitize data beforehand. |
| “`Set.copyOf` keeps all elements and iteration order.” | It deduplicates elements and does not guarantee order; do not rely on order in logic. |
| “`toUnmodifiableMap` automatically picks a value on duplicate keys.” | The overload without a merge function throws `IllegalStateException`; provide a `mergeFunction` if duplicates should be handled. |
| “`Optional.orElseThrow()` returns `null` when empty.” | It throws `NoSuchElementException`; choose a default value or business exception when appropriate. |
| “You must install JDK 10 to use Java 10 features.” | These features are retained in newer Java releases; choose a currently supported JDK for applications. |

## 9. Knowledge Self-Check

**Question 1.** Given `var number = 1;`, is the statement `number = 1L;` valid?

**Answer:** No; `number` is inferred as `int`, and a `long` value cannot be assigned to `int` without an explicit cast.

**Question 2.** If you create `var snapshot = List.copyOf(source);` and then add an element to `source`, does `snapshot` automatically grow in size?

**Answer:** No; when `source` is a mutable collection, `snapshot` is independent of structural changes made after copying. However, if the elements are mutable objects, their internal state can still change.

**Question 3.** When collecting a Stream into a `Map` where two elements produce the same key, what must you do to get an intentional result?

**Answer:** Use `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)` with an explicit merge rule (such as `Integer::sum` for counting); otherwise, the overload without a merge function throws an exception.

**Question 4.** Why does Java code containing `List.of` not by itself prove that `List.of` is a Java 10 feature?

**Answer:** `List.of` has existed since Java 9; Java 10 introduced `List.copyOf` and the `toUnmodifiable...` collectors. Keep track of the release version in which each API was introduced.

## 10. Official Documentation for Further Reference

- [Oracle — Java Language Changes: Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html).
- [Oracle — Creating Unmodifiable Lists, Sets, and Maps (JDK 25)](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html).
- [Oracle — Collectors API (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html).
- [Oracle — Optional API (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html).
- [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286).
- [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322).

These links are provided to look up the original specifications and Javadocs for APIs still in use, not as a list of legacy features to re-adopt.