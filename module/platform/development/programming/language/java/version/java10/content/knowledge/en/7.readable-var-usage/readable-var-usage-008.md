# Reading `var` Code Outside the IDE via Documentation and Diffs

> **Scope:** A guide to reading, determining types, and reviewing `var` declarations when you only have source code, Javadoc/API documentation, and change comparisons (Git diffs or pull request Changes views). The rules come from Java 10's **local-variable type inference** feature and still apply on modern JDKs. Neither outdated Java 10 nor a specific IDE tool is required.

## 1. Why Learn to Read `var` Outside an IDE?

Inside an IDE, a reader can hover over `var` to see the inferred type. However, a pull request, emailed diff, Markdown document, mobile code review screen, or build log snippet may **lack hover type information**. In that situation, seeing only:

```java
var result = repository.findActive();
```

is **not enough** to claim `result` is `List<Customer>`, `Set<Customer>`, or `Optional<Customer>`. You must look up the actual signature of `findActive()` (and the related classes and generic types) in the code version under review.

The goal is to answer four questions with **verifiable evidence**:

1. What **static type** does the compiler infer for `var` right at the initializer?
2. Does that type come from a literal, constructor, generic method, internal method signature, or Stream transformation?
3. Does the diff alter the initializer, method signature, type arguments, overloads, or variable usage in a way that changes inference?
4. Is the inferred type clear to reviewers and faithful to business constraints, or should an explicit type be written?

The steps in this lesson use currently supported Java Language Specification (JLS) rules and Java APIs. For application code, **the real signature in the commit under inspection** matters more than guessing from a method name.

## 2. Foundational Rule: `var` Is Static Typing, Not Dynamic Typing

`var` appeared for initialized local variables in Java 10. The compiler **infers the type from the initializer expression** and uses that type to check all subsequent usages.

```java
var title = "Java";                // String
var count = 5;                     // int
var amount = 5L;                   // long
var names = java.util.List.of("An", "Binh"); // List<String>
```

After the first line, `title` is a `String` variable. Assigning `title = 123;` is a compile error; `var` does not allow a variable to change type at runtime.

**Point with major impact when reading code:** a `var` initializer is treated as a **standalone expression**, receiving no *target type* from a left-hand variable declaration. Consequently:

```java
java.util.List<String> a = new java.util.ArrayList<>();
var b = new java.util.ArrayList<>();
```

- `a` has declared type `List<String>`. The left-hand side provides a target type that lets the diamond operator `<>` infer `String`.
- `b` has inferred type `ArrayList<Object>` when using the no-argument constructor with no other type context constraining parameter `E`.
- The two lines are **not equivalent** merely because both create an empty list. A refactor replacing an explicit declaration with `var` can silently lose generic constraints even while the code still compiles.

Read from right to left: **find the initializer's type first, then determine the variable's type**. Do not rely on the variable name or what the variable will hold later.

## 3. Step-by-Step Type Tracing Without IDE Hover

### Step 1 — Locate the Full Declaration and Initializer

Examine the entire expression after `=`, not just the start of the line. For multi-line initializers, trace all the way to the semicolon:

```java
var activeNames = names.stream()
        .filter(name -> name.length() >= 3)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

You cannot infer `activeNames` just from seeing `stream()`. You must read `filter` and **the entire** `collect` call. If the initializer is an internal method call, navigate to the **exact method declaration** in the commit being reviewed.

### Step 2 — Identify the Source Providing the Type

| Initializer Form | How to Find Static Type Outside an IDE | Example |
| --- | --- | --- |
| Literal or operation | Apply Java expression typing rules | `var n = 10;` → `int`; `var n = 10L;` → `long`. |
| `new` with explicit type arguments | Type of the object creation expression | `var list = new ArrayList<String>();` → `ArrayList<String>`. |
| `new` with diamond `<>` | Check **constructor arguments** and any actual target type | `var list = new ArrayList<>();` → `ArrayList<Object>` when there are no arguments. |
| Regular method | Look up **return type** in declaration/Javadoc | `var ids = loadCodes();`; if `loadCodes(): List<String>`, type is `List<String>`. |
| Generic method | Read type parameters, arguments, type witnesses, and inference | `var empty = Collections.emptyList();` → `List<Object>` without other context. |
| Stream chain | Track generic types through each step and final collector | `List<String>` → `filter` → `toUnmodifiableList` yields `List<String>`. |
| `Optional` | Check type of value wrapped inside `Optional` | `Stream<String>.findFirst()` → `Optional<String>`. |
| Cast expression | Type of the entire cast expression | `var text = (String) object;` → `String`. |

If you cannot locate the exact version's signature, the right conclusion is **"insufficient information to determine type"**. Never assert a type based on names like `load`, `find`, `getAll`, or sample data seen in a screenshot.

### Step 3 — Read Signatures in Javadoc or Source Code

For example, the Javadoc of `Collections.emptyList()` shows a generic method returning `List<T>`, with no arguments to pin down `T`:

```java
var unknown = java.util.Collections.emptyList();          // List<Object>
java.util.List<String> known = java.util.Collections.emptyList();
var explicit = java.util.Collections.<String>emptyList(); // List<String>
```

The first line lacks a target type from `var`, so `T` is inferred as `Object`. The second line gets its target from the `List<String>` declaration; the third uses a **type witness** `<String>`.

For an internal method:

```java
static java.util.List<String> loadCodes() {
    return java.util.List.of("A1", "B22");
}

// Inside a method:
var codes = loadCodes(); // List<String>, because loadCodes() declares so.
```

Also inspect type parameters of the **enclosing class** when calling a generic repository/service. For example, a method with signature `T findById(ID id)` on a generic class can only be fully resolved once `T` and `ID` on the receiver object are known. Never assume every `findById` returns `Optional<T>`; the exact contract depends on the library and project.

### Step 4 — Trace Each Type-Affecting Transformation

```java
var matches = loadCodes().stream()
        .filter(s -> s.startsWith("B"))
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

If `loadCodes()` returns `List<String>`: `stream()` yields `Stream<String>`; `filter(...)` stays `Stream<String>`; the terminal collector returns `List<String>`. `var matches` therefore has type `List<String>`.

You do not need to know which internal collection class the compiler allocates to determine the **static type**. At the same time, do not infer mutability from concrete class assumptions alone: `Collectors.toUnmodifiableList()` produces a list that forbids structural updates.

### Step 5 — Inspect Variable Usages and Overloads

After determining the inferred type, check how the variable is passed to methods, especially where overloads exist. `Object value = "abc";` and `var value = "abc";` can select two different overloads because their static types are `Object` and `String`, respectively.

Also watch for APIs expecting `List<String>`: a variable `var data = new ArrayList<>();` has type `ArrayList<Object>` and cannot be passed directly where `List<String>` is required. If the code compiled prior to refactoring, a diff altering type arguments may be the cause of a broken build.

### Step 6 — Check What Changed in the Diff

Compare **the `var` declaration line, the initializer, and the called method signatures**, including changes in other files. The central question is: "If we replaced `var` with the type inferred by the compiler in the old commit and in the new commit, do both types still satisfy the contract?"

### Step 7 — Verify with the Compiler When Possible

If you have permission to run the code, compile or run tests using a supported JDK. The compiler catches type mismatches, overload errors, and generic mismatches. However, **a `var` declaration that widened to `ArrayList<Object>` can still compile**; a green build alone does not prove the original generic intent was preserved.

## 4. Standalone Lab: Inferring Types from Signatures and Source Data

This lesson uses a modern vendor-supported JDK (such as a currently maintained JDK 21 or 25 LTS distribution). JDK 10 is not required. The example intentionally uses `Collectors.toUnmodifiableList/Map`, introduced in Java 10 and still present in modern JDKs.

Check versions:

```bash
java -version
javac -version
```

Save the complete program as **`ReadVarWithoutIde.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class ReadVarWithoutIde {
    static List<String> loadCodes() {
        return List.of("A1", "B22", "C333");
    }

    static Map<String, Integer> lengthsOf(List<String> codes) {
        return codes.stream()
                .collect(Collectors.toUnmodifiableMap(
                        s -> s, String::length));
    }

    static String choose(Object x) { return "Object"; }
    static String choose(String x) { return "String"; }

    public static void main(String[] args) {
        // Types come from internal method signatures.
        var codes = loadCodes();                 // List<String>
        var lengths = lengthsOf(codes);          // Map<String, Integer>

        // Types come from generic APIs and Stream steps.
        var longCodes = codes.stream()
                .filter(s -> s.length() > 2)
                .collect(Collectors.toUnmodifiableList()); // List<String>
        var match = codes.stream()
                .filter(s -> s.startsWith("B"))
                .findFirst();                             // Optional<String>
        var total = lengths.values().stream()
                .mapToInt(Integer::intValue).sum();        // int

        // Check case where diamond widens generic to Object.
        var mixed = new ArrayList<>();           // ArrayList<Object>
        mixed.add("text");
        mixed.add(42);

        // Explicit declaration preserves String type argument.
        List<String> typed = new ArrayList<>();
        typed.add("safe");

        var genericEmpty = Collections.emptyList(); // List<Object>
        List<Object> compileTimeProof = genericEmpty;
        var typedEmpty = Collections.<String>emptyList(); // List<String>

        // Overload depends on static type, not runtime type.
        var label = "ready"; // String
        Object asObject = label;

        System.out.println("codes: " + codes);
        System.out.println("longCodes: " + longCodes);
        System.out.println("length(B22): " + lengths.get("B22"));
        System.out.println("total length: " + total);
        System.out.println("first B: " + match.orElse("missing"));
        System.out.println("mixed: " + mixed);
        System.out.println("typed: " + typed);
        System.out.println("empty sizes: "
                + compileTimeProof.size() + "/" + typedEmpty.size());
        System.out.println("choose(label): " + choose(label));
        System.out.println("choose(asObject): " + choose(asObject));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac ReadVarWithoutIde.java
java ReadVarWithoutIde
```

### Stdout Output

```text
codes: [A1, B22, C333]
longCodes: [B22, C333]
length(B22): 3
total length: 9
first B: B22
mixed: [text, 42]
typed: [safe]
empty sizes: 0/0
choose(label): String
choose(asObject): Object
```

### Why This Output Is Produced

1. `loadCodes()` explicitly declares return type `List<String>`. Reading its signature alone confirms `codes` has type `List<String>`, without opening an IDE.
2. `lengthsOf(List<String>)` returns `Map<String,Integer>`; therefore `lengths` is also `Map<String,Integer>`. `Map.get("B22")` returns `3`.
3. `filter` preserves the element type in the Stream. `Collectors.toUnmodifiableList()` collects `List<String>` in encounter order `B22, C333`.
4. `findFirst()` on `Stream<String>` returns `Optional<String>`. `.orElse("missing")` produces `B22` on this dataset.
5. `lengths.values()` holds `Integer` values; `mapToInt(Integer::intValue).sum()` returns `int` equal to `2 + 3 + 4 = 9`. Summing does not depend on `Map` iteration order.
6. `new ArrayList<>()` in `var mixed` lacks element type info; its type is `ArrayList<Object>`, so adding both a string and an integer is valid. This is a cautionary example, **not a recommendation to store mixed-type data**.
7. `typed` preserves `List<String>` on the left; `genericEmpty` is `List<Object>`; `typedEmpty` gets `List<String>` via a type witness. `List<Object> compileTimeProof = genericEmpty;` proves the static type relationship; the `0/0` sizes reveal nothing about generic types at runtime.
8. `label` has type `String` so it calls `choose(String)`. `asObject` has static type `Object` so it calls `choose(Object)` even though both point to the same `"ready"` string at runtime.

There is no nondeterministic order in the output: `List.of(...)` preserves element order and the Stream in the lab preserves encounter order; the code does not print `Map` key iteration order.

## 5. Reading Diffs: Typical Scenarios

### Scenario A — Replacing an Explicit Type with `var` Loses the Generic Type

Original:

```java
List<String> tags = new ArrayList<>();
tags.add("java");
```

After refactoring:

```java
var tags = new ArrayList<>();
tags.add("java");
```

Looking only at these two lines, it looks like "shortening the declaration." Yet the original is `List<String>`, while the new version is `ArrayList<Object>`. `tags.add("java")` stays valid, so a review relying solely on a green build can miss the contract change.

The following snippet illustrates the problem:

```java
// Illustrative snippet in a class with method acceptTags(List<String>).
acceptTags(tags); // The var ArrayList<Object> version cannot be passed to List<String>.
```

Intentional fix:

```java
var tags = new ArrayList<String>(); // ArrayList<String>
```

Or keep `List<String> tags = new ArrayList<>();` if you want the variable's type to be the `List` interface. Both options preserve the `String` type argument, yet **their static variable types still differ** (`ArrayList<String>` vs. `List<String>`), which can affect overloads in subsequent calls.

### Scenario B — The `var` Line Is Unchanged, Yet the Method's Return Type Changed

Suppose the old commit had:

```java
static List<String> loadCodes() {
    return List.of("A1", "B22");
}
```

And the new commit changes the contract to:

```java
static java.util.Collection<String> loadCodes() {
    return List.of("A1", "B22");
}
```

At the call site:

```java
var codes = loadCodes();
```

the `var` declaration line **has no diff**. However, the static type of `codes` shifts from `List<String>` to `Collection<String>` per the new signature. A call `codes.get(0)` that was valid before **no longer compiles** afterward, because `Collection` does not declare `get(int)`.

This is why reading a single diff hunk around `var` is often insufficient. Navigate to the method definition in the same revision (or the library's published Javadoc) and audit affected call sites.

### Scenario C — Changing the Initializer Alters the Primitive Type

```diff
- var retryDelay = 10;
+ var retryDelay = 10L;
```

In the old version, `retryDelay` is `int`; in the new version, `long`. This seemingly minor change can alter overload selection `send(int)`/`send(long)`, break casts at usage sites, or change arithmetic results. You must read **the exact literal suffix** and the static type inferred by the JLS.

For more complex expressions, check numeric promotion and conversion rules rather than guessing from the variable name `retryDelay`.

### Scenario D — Generic Factory Lacking Information on the Right-Hand Side

```diff
- List<String> names = Collections.emptyList();
+ var names = Collections.emptyList();
```

The old version has `List<String>` via target typing; the new version gets `List<Object>`. If you want to use `var`, write:

```java
var names = Collections.<String>emptyList();
```

Similarly, `var result = Optional.empty();` by default can infer `Optional<Object>` without additional constraints. Read the Javadoc and use a type witness or explicit declaration when the domain type is not obvious.

### Scenario E — Reading Overloaded Method Calls

```java
static String render(Object value) { return "generic"; }
static String render(String value) { return "text"; }

// Inside a method:
Object token = "A";
var inferred = "A";
render(token);    // render(Object)
render(inferred); // render(String)
```

The same `"A"` value with different static types resolves to different overloads. When reviewing a diff that changes `Object token = ...` to `var token = ...`, check whether any overloads depend on the argument type. Only make this review comment when such overloads actually exist; do not speculate without reading signatures.

## 6. Documentation to Consult in Order

### 6.1. Javadoc and API Declarations

For an initializer like `var items = Collections.emptyList();`, a sensible lookup order is:

1. Check the **API page for the exact JDK/library version**.
2. Read the generic signature (`<T> List<T> emptyList()`).
3. Inspect the actual arguments, type witnesses, and target type at the usage site.
4. Deduce the type of **the entire initializer**, then determine the type of `var`.
5. Check extra constraints: nullability, mutability, exception contracts, ordering, and lifetime if they affect business logic.

For project-authored classes/methods, open the declaration in the exact commit under review; documentation from another release may be out of date relative to the source. If you only have a diff snippet without the declaration, explicitly note what needs verification before approving.

### 6.2. JLS for Resolving Subtle Cases

JLS `14.4.1 defines how the compiler infers the type of a `var` local variable declaration. When expressions involve generics or diamond `<>`, combine rules for method invocation (`15.12`), class instance creation (`15.9`), and type inference (`18`). You do not need to memorize the entire JLS to review a PR; consult it only when a case goes beyond what can be reliably deduced from API signatures and verification examples.

JEP 286 explains why local-variable type inference applies only to narrow scopes where the initializer carries enough information to preserve readability. This design context helps reviewers assess **clarity**, beyond whether the code satisfies the compiler.

### 6.3. Match the Exact API Source and Version

- `List.of(...)` was introduced in Java 9; it can be used to trace types when reading `var` in Java 10+ projects, but **should not be mislabeled as a new Java 10 feature**.
- `Collectors.toUnmodifiableList()` and `toUnmodifiableMap(...)` appeared in Java 10 and remain supported on modern JDKs.
- `Stream.toList()` was added **after Java 10**; when encountering it in modern diffs, consult the right version's Javadoc and do not conflate it with every `Collector`.
- Third-party library behavior can change across versions. Do not project a current release's signature or contract onto an older commit.

## 7. Tools for Reading Diffs and Source Code Without an IDE

When you have a valid Git checkout and repository access, common commands include:

```bash
# Compare changes against the base branch (adjust branch name to your repository).
git diff --unified=8 main...HEAD -- src/main/java

# View a full file at the current commit.
git show HEAD:src/main/java/com/example/Service.java

# Search for a method signature in the project source.
rg -n 'loadCodes\\(' src/main/java

# Inspect where return types, initializers, or type arguments changed.
git diff --word-diff=plain main...HEAD -- src/main/java
```

The path `src/main/java/com/example/Service.java` and branch name `main` **are merely illustrative** of a typical repository layout; substitute your actual paths and branch names. If the project does not use Git or you only have a web UI, use the pull request's **Files changed** view and its per-commit file viewer. When grepping across files, check classes, interfaces, generic methods, and related overloads.

Stay aware of hidden diff context: Git truncates context lines by default. Expand context, open the full file, or trace into called methods when an initializer spans multiple lines, relies on hidden imports, or involves generic-dependent types.

After cross-checking, if you can run the code:

```bash
javac -Xlint:all ReadVarWithoutIde.java
java ReadVarWithoutIde
```

The compiler catches unassignable types and signature mismatches. `-Xlint:all` adds several warnings, **yet the compiler will not warn on every case where `var` unintentionally infers `Object`**. Checking static types and business contracts remains the reviewer's responsibility.

### Example Actionable Review Comment

> In this diff, `List<String> tags = new ArrayList<>()` was changed to `var tags = new ArrayList<>()`. With the new initializer, the inferred type becomes `ArrayList<Object>`, dropping the `String` constraint. Please keep `List<String>` or change the right-hand side to `new ArrayList<String>()`; then check call sites and overloads using `tags`.

Good feedback pinpoints **the exact line, old/new types, consequences, and a concrete fix**. Avoid blanket comments like "do not use `var`" since many initializers are completely clear and safe.

## 8. Misconceptions When Reading `var` Outside an IDE

| Misconception | Reality to Verify |
| --- | --- |
| "`var` is dynamic typing." | `var` is static type inference at compile time; it does not change type on later assignments. |
| "Variable name `users` must mean `List<User>`." | Type comes from the initializer and API signature, not the variable name. |
| "`new ArrayList<>()` always gets its type from later uses." | With `var`, the initializer receives no target from the left-hand side; it typically infers `Object` without constraints. |
| "If the code compiles, the `var` refactor is safe." | It may compile with a generic widened to `Object`, losing type safety. |
| "Runtime printed output proves the generic type." | Type erasure means runtime output cannot prove `List<String>` vs. `List<Object>`. |
| "`var result = getData()` is definitely a `List`." | Must check the signature of `getData()` at the exact commit. |
| "The diff did not touch the `var` line, so the type did not change." | Method return types, generic instantiations, or dependency APIs may have changed elsewhere. |
| "`var value = null;` is valid like in dynamic languages." | Invalid because standalone `null` provides no type to infer. |
| "`var fn = x -> x.toString();` is always valid." | A standalone lambda needs a functional interface target type; `var` does not supply one. |
| "Every `var` is hard to read." | `var file = new File(path)` or `var names = List.of("A","B")` can be plenty clear; judge by initializer and context. |

Do not confuse `var` on local variables with `var` in lambda parameter declarations introduced in Java 11. That is a separate syntactic form with its own scope, and does not alter Java 10's local-variable reading rules discussed here.

## 9. Exercises for Reading Code Outside an IDE

### Exercise 1 — Infer Types from Javadoc and Signatures

Given:

```java
static List<String> getNames() {
    return List.of("An", "Binh");
}

// Inside a method:
var a = getNames();
var b = Collections.emptyList();
var c = Collections.<String>emptyList();
var d = new ArrayList<>(getNames());
```

**Answer:** `a` has type `List<String>`; `b` has type `List<Object>` because there is no target from the left-hand side; `c` is `List<String>` via the type witness; `d` is `ArrayList<String>` because the constructor argument carries `String` type info. The goal is determining **static types**, not guessing from list values.

### Exercise 2 — Spot the Discrepancy in a Refactor

```diff
- List<String> codes = new ArrayList<>();
+ var codes = new ArrayList<>();
```

**Answer:** The new version is `ArrayList<Object>`. Adding a `String` may still work at runtime, yet the generic constraint changed; fix it to `var codes = new ArrayList<String>();` or keep the original declaration. Also remember to evaluate the shift in variable static type from interface to concrete class.

### Exercise 3 — Line Unchanged, Signature Changed

An older version of a method returns `List<String>`; the new version returns `Collection<String>`. The call site keeps `var rows = fetchRows();`. Is `rows.get(0)` still valid?

**Answer:** No longer valid when `rows` is inferred as `Collection<String>`; that interface does not define `get(int)`. Reviewers must check both method signature diffs and usages of `rows`, even when the `var` line itself is unchanged.

### Exercise 4 — Determine Type Through a Stream

```java
var lengths = List.of("A", "BBB").stream()
        .map(String::length)
        .collect(Collectors.toUnmodifiableList());
```

**Answer:** `List.of(...)` yields `List<String>`; `map(String::length)` produces `Stream<Integer>`; the collector returns `List<Integer>`. `lengths` has type `List<Integer>`. The fact that `var` provides no target from the left-hand side does not stop the method reference from getting its target from `map`'s parameter.

### Exercise 5 — Literals Affecting Overloads

```java
static String f(int x) { return "int"; }
static String f(long x) { return "long"; }

// Inside a method:
var a = 1;
var b = 1L;
System.out.println(f(a));
System.out.println(f(b));
```

**Answer:** Prints `int` then `long`. Only the `L` suffix differs, yet the variable's static type and selected overload changed. This is the sort of detail easily missed in a quick diff scan.

### Exercise 6 — Is There Enough Evidence?

Given a diff containing only:

```java
var result = repository.findActive();
```

**Answer:** Not enough basis to determine the type. You must find the static type of `repository`, the signature of `findActive()` (including generic type parameters and overloads), and the corresponding library/source version. If missing, leave a review comment asking for the signature or context; never fill in a type by guessing.

## 10. Checklist for Reviewing `var` Outside an IDE

- [ ] Read the **entire initializer** to the semicolon, including generic methods, lambdas, collectors, and casts.
- [ ] Determine static types from declarations/Javadoc, not variable names or printed values.
- [ ] Check API definitions for the **exact version** and internal methods at the **exact commit**.
- [ ] Inspect diamond `<>`, `Collections.emptyList()`, `Optional.empty()`, and generic factories lacking target types.
- [ ] Distinguish interfaces, concrete types, and generic type arguments after refactoring.
- [ ] Look for related changes in other files: return types, overloads, type parameters, dependencies.
- [ ] Review affected call sites, especially overloads and subtype-specific methods.
- [ ] Watch for differences between static types and runtime object classes.
- [ ] Compile and test when possible; do not treat a green build as sufficient proof of `var` clarity.
- [ ] When proposing fixes, state the exact old/new types, impact, and a concrete correction.
- [ ] Verify all 10 stdout lines of `ReadVarWithoutIde.java`.

## 11. When to Keep `var`, When to Write the Type Explicitly?

Keep `var` if the initializer is concise and clearly conveys the meaningful type to readers, such as `var name = "Java";`, `var count = 3;`, or `var codes = List.of("A", "B");`. Choose an explicit type if the initializer is an internal method with an ambiguous name, a generic factory lacking type argument info, or a complex pipeline whose result forces reviewers to jump across multiple files to identify the contract.

In code tied to type safety or overload selection, the clarity of an explicit `List<Customer>` or `Map<Id,Order>` declaration often outweighs the few characters saved by `var`. The final call rests on **code readability and API contracts**, with no rule banning or mandating `var` for every variable.

The skill to practice is reconstructing static types from initializers and documentation, then comparing those types across two code revisions. This skill remains directly relevant for modern Java code reviews and documentation.

## Official References

- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): scope, goals, and design boundaries of `var`.
- [Java Language Specification — Local Variable Declarations, `14.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): how `var` local variable declarations infer types.
- [Java Language Specification — Method Invocation Expressions, `15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): inference, call checking, and overload resolution.
- [Java Language Specification — Type Inference, `18](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): foundations of generic type inference.
- [Oracle Java 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): using `var` on modern JDKs.
- [Java SE API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html), [List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), and [Collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): looking up method signatures and contracts without an IDE.