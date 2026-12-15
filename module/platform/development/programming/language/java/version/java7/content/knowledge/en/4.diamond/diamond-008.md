# Java 7 — Refactoring Verbose Declarations with Diamond While Preserving Type Contracts

## Objectives

When Java code uses nested generics, variable declarations and object creation can repeat a very long type argument list:

```java
Map<String, List<Integer>> scores =
        new LinkedHashMap<String, List<Integer>>();
```

Since Java 7, the **diamond operator** `<>` lets the compiler infer the type arguments of the instantiated class in an appropriate context:

```java
Map<String, List<Integer>> scores = new LinkedHashMap<>();
```

Both snippets create the same kind of `LinkedHashMap` object and keep the **declared variable type** as `Map<String, List<Integer>>`. This is a refactoring that reduces syntactic repetition **without intentionally changing the type contract**. This capability remains supported in current JDKs.

After this lesson, you will be able to:

1. Spot redundant generic repetition in `new` expressions and shorten it to `<>`.
2. Preserve compile-time constraints such as `Map<String, List<Integer>>`, element types, and the API visible to callers.
3. Preserve the exact concrete implementation, initialization semantics, iteration order, mutability, and object side effects.
4. Distinguish diamond from **raw types** and from modern Java's `var`.
5. Verify refactoring using programs with before/after outputs, negative compile-time test cases for mistyped code, and behavioral checks.

The programs run on **JDK 17+**, while introducing the diamond syntax available since Java 7 and still relevant today.

## 1. What Does "Preserving the Type Contract" Mean?

Separate three things that look similar:

- **Declared type at the usage site:** `Map<String, List<Integer>>` states that keys are `String` and values are `List<Integer>`. This is the information the compiler uses to catch inserting the wrong type into the map.
- **Concrete class instantiated:** `new LinkedHashMap<...>()` creates a `LinkedHashMap`. Its iteration-order guarantees differ from `HashMap`; changing the class name can change behavior.
- **Contents and operational policy:** Whether inner lists are mutable, how data is populated, whether objects are shared across callers, and whether concurrency needs protection.

Replacing `new LinkedHashMap<String, List<Integer>>()` with `new LinkedHashMap<>()` **only changes how type arguments are written at instantiation**. Type inference relies on expression context and generic constructor bounds. Changing `LinkedHashMap` to `HashMap`, `ArrayList` to an unmodifiable collection, or `List<Integer>` to `List<Object>` are **different changes** that must be reviewed separately.

### Why must you keep `<>`?

```java
Map<String, List<Integer>> a = new LinkedHashMap<>();
Map<String, List<Integer>> b = new LinkedHashMap();
```

These are **two illustrative lines**, not a standalone program. `a` uses diamond, so the compiler infers the type arguments. `b` creates a **raw type** `LinkedHashMap`, typically triggering an unchecked conversion warning when assigned to a parameterized type. Raw types weaken compile-time type checking. **Never delete the `<>` brackets** while shortening declarations.

## 2. Safe Transformation Rules

Common pattern:

```java
// Before: repeating type arguments on both sides.
Map<String, List<Integer>> groups =
        new LinkedHashMap<String, List<Integer>>();

// After: keeping the left-hand side and instantiated class unchanged.
Map<String, List<Integer>> groups = new LinkedHashMap<>();
```

The example above shows **two alternatives for the same declaration**; do not put both in the same scope because `groups` would be duplicated.

Step-by-step transformation rules:

1. **Keep the left-hand type unchanged.** Do not alter `Map<String, List<Integer>>`, field/parameter names, visibility, or method type parameters.
2. **Keep the class after `new` unchanged.** `LinkedHashMap` stays `LinkedHashMap`; `ArrayList` stays `ArrayList`.
3. **Keep constructor arguments unchanged.** If there were initial capacity, comparator, or source collection arguments, do not delete or modify them just to use diamond.
4. **Replace only the redundant type arguments after the generic class name** with `<>`.
5. **Compile immediately.** If the compiler cannot infer an appropriate type or no longer resolves the same constructor, do not treat the transformation as safe.
6. **Test critical behavior.** Check data, ordering, object mutation, and APIs used by callers.

Example with a list:

```java
List<Integer> values = new ArrayList<Integer>(); // Before
// Equivalent:
List<Integer> values = new ArrayList<>();        // After
```

Within one scope, keep **only one of the two lines**. The new list is still an `ArrayList` and still allows adding `Integer`; adding `String` remains a type error. Diamond does not allocate an extra collection, add a wrapper, or act as cast syntax.

### Change classification table

| Transformation | Pure diamond shortening? | Reason |
| --- | --- | --- |
| `new ArrayList<Integer>()` → `new ArrayList<>()` inside `List<Integer>` | Yes, if compile/tests still pass | Removes redundant type arguments only |
| `new LinkedHashMap<String, List<Integer>>()` → `new LinkedHashMap<>()` | Yes, if type inference context fits | Preserves concrete class |
| `new LinkedHashMap<>()` → `new HashMap<>()` | No | May change iteration order |
| `List<Integer>` → `List<Object>` | No | Alters generic contract and valid assignments |
| `new ArrayList<>()` → `List.of(...)` | No | Constructor, initial contents, and mutability may differ |
| `new LinkedHashMap<>()` → `new LinkedHashMap()` | No | Creates a raw type and can emit unchecked warnings |
| `Map<String, List<Integer>> x` → `var x` | No | Changes how the compiler determines the variable's type; evaluate separately |

This lesson performs **only type argument shortening in object creation expressions**. Other changes are not automatically safe merely because they also make the code look shorter.

## 3. Experiment A — Before/After Refactor with Nested Generics

**Requirement:** Store lists of scores grouped by category. The map must preserve insertion order of groups; inner lists must remain mutable. Methods must return `Map<String, List<Integer>>`, and before/after data must be equal.

Use `LinkedHashMap` to guarantee insertion-order iteration and `ArrayList` to hold scores. Implement two methods: `before()` writes full type arguments, `after()` uses diamond. The two methods must differ only in **syntax**, not in data initialization logic.

Save as `DiamondRefactorDemo.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DiamondRefactorDemo {
    private static Map<String, List<Integer>> before() {
        Map<String, List<Integer>> groups =
                new LinkedHashMap<String, List<Integer>>();
        List<Integer> core = new ArrayList<Integer>();
        core.add(7);
        core.add(9);
        groups.put("core", core);

        List<Integer> api = new ArrayList<Integer>();
        api.add(8);
        groups.put("api", api);
        return groups;
    }

    private static Map<String, List<Integer>> after() {
        Map<String, List<Integer>> groups = new LinkedHashMap<>();
        List<Integer> core = new ArrayList<>();
        core.add(7);
        core.add(9);
        groups.put("core", core);

        List<Integer> api = new ArrayList<>();
        api.add(8);
        groups.put("api", api);
        return groups;
    }

    public static void main(String[] args) {
        Map<String, List<Integer>> oldValue = before();
        Map<String, List<Integer>> newValue = after();

        System.out.println("before=" + oldValue);
        System.out.println("after=" + newValue);
        System.out.println("equal=" + oldValue.equals(newValue));
        System.out.println("sameClass=" + oldValue.getClass().equals(newValue.getClass()));
        System.out.println("firstKey=" + newValue.keySet().iterator().next());

        newValue.get("core").add(10);
        System.out.println("mutable=" + newValue.get("core"));
    }
}
```

Run from the file's directory:

```bash
javac --release 17 -encoding UTF-8 DiamondRefactorDemo.java
java DiamondRefactorDemo
```

Verified output:

```text
before={core=[7, 9], api=[8]}
after={core=[7, 9], api=[8]}
equal=true
sameClass=true
firstKey=core
mutable=[7, 9, 10]
```

**Interpreting the evidence:**

- `before` and `after` have identical contents; `Map.equals` compares corresponding entries. This is evidence for data equality, not automatic proof of every property.
- `sameClass=true` because both instantiate `LinkedHashMap`. Diamond does not change the instantiated implementation.
- `firstKey=core` demonstrates `LinkedHashMap` insertion order when `"core"` is added before `"api"`. Accidentally switching to `HashMap` would break that ordering guarantee.
- `mutable=[7, 9, 10]` shows the list created with `ArrayList` still permits appending elements. Diamond does not convert a mutable collection into an immutable one.
- In both methods, callers still see only the signature `Map<String, List<Integer>>`; the `new` site does not alter the method's return type.

**Test limitations:** The example uses two independent objects and small data. In real applications, also verify callers that rely on object sharing, null policies, ordering, thread safety, performance, and constructor side effects. Do not extrapolate one successful run to every scenario.

## 4. Diamond Infers from Type Context

### 4.1. Variable declaration context

```java
Map<String, List<Integer>> groups = new LinkedHashMap<>();
List<Integer> scores = new ArrayList<>();
```

The compiler sees the desired declaration type on the left and checks whether the generic constructor call can create a compatible instance. `<>` is not a fixed `Object` type; type arguments are inferred from context.

Note that both **the left-hand type** and **the right-hand constructor** play distinct roles. Declaring `Map<String, List<Integer>>` constrains values accessed via `groups`; choosing `LinkedHashMap` determines the runtime implementation.

### 4.2. Return type and method argument context on JDK 17+

In Java 17+ code, diamond is also very useful when a `new` expression appears directly inside a `return` or as an argument to a method with a clear generic signature. Context supplies the information for type inference.

Save as `DiamondContextsDemo.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DiamondContextsDemo {
    private static Map<String, List<Integer>> createReport() {
        return new LinkedHashMap<>();
    }

    private static List<Integer> createBucket() {
        return new ArrayList<>();
    }

    private static void addBucket(Map<String, List<Integer>> report) {
        report.put("java", new ArrayList<>());
        report.get("java").add(17);
    }

    public static void main(String[] args) {
        Map<String, List<Integer>> report = createReport();
        addBucket(report);
        System.out.println("report=" + report);

        List<Integer> scores = createBucket();
        scores.add(21);
        System.out.println("scores=" + scores);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DiamondContextsDemo.java
java DiamondContextsDemo
```

Output:

```text
report={java=[17]}
scores=[21]
```

In `createReport`, the return type explicitly specifies `Map<String, List<Integer>>`; `new LinkedHashMap<>()` can infer appropriate type arguments in that context. In `addBucket`, the `report.put` parameter expects a `List<Integer>` value, so `new ArrayList<>()` creates a matching list to pass. The experiment also confirms the created lists remain mutable.

Do not assume the compiler always infers "what you had in mind" everywhere you write `new Foo<>()`. When context is weak or overly broad, the inferred type may be wider than expected; with complex generic bounds or overloads, verify the result via compilation and API signatures. Do not delete an explicit type argument merely because `<>` looks visually valid.

### 4.3. Deeper nested generics

```java
Map<String, Map<String, List<Integer>>> index =
        new LinkedHashMap<>();
Map<String, List<Integer>> section = new LinkedHashMap<>();
List<Integer> chapterScores = new ArrayList<>();
chapterScores.add(17);
section.put("chapter", chapterScores);
index.put("java", section);
```

This snippet is **illustrative inside a method**, not a standalone program. The constraints `String`, `Map<String, List<Integer>>`, and `List<Integer>` remain clearly visible at variable declarations. Reducing repeated type arguments does not remove type checking.

If nesting becomes too deep to read comfortably, consider introducing a data class with clear domain naming. That is a **separate design change**, not a required step of a diamond refactor.

## 5. Preserving Implementation and Non-Type-System Behavior

Suppose original code relies on `LinkedHashMap` to display entries in insertion order:

```java
Map<String, List<Integer>> values =
        new LinkedHashMap<String, List<Integer>>();
```

Corresponding diamond refactor:

```java
Map<String, List<Integer>> values = new LinkedHashMap<>();
```

If an editor accidentally changes it to `new HashMap<>()`, **the variable type is still `Map<String, List<Integer>>`** and the compiler may accept it, yet the **insertion-order iteration requirement** is no longer guaranteed. The type contract is only part of a program's contract; preserving behavior also requires attention to class and constructor semantics.

### Verification program: `DiamondContractDemo.java`

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class DiamondContractDemo {
    private static Map<String, List<Integer>> create() {
        Map<String, List<Integer>> values = new LinkedHashMap<>();
        List<Integer> bucket = new ArrayList<>();
        bucket.add(5);
        values.put("stable", bucket);
        return values;
    }

    public static void main(String[] args) {
        Map<String, List<Integer>> values = create();
        System.out.println("implementation=" + values.getClass().getSimpleName());
        System.out.println("first=" + values.keySet().iterator().next());
        System.out.println("value=" + values.get("stable").get(0));

        values.get("stable").set(0, 6);
        System.out.println("afterUpdate=" + values);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DiamondContractDemo.java
java DiamondContractDemo
```

Output:

```text
implementation=LinkedHashMap
first=stable
value=5
afterUpdate={stable=[6]}
```

This lesson highlights three properties to verify when shortening collection code: **concrete class**, **required data access order**, and **mutability**. To test the ordering contract with multiple entries, also run Experiment A containing both `core` and `api`.

### Changes to avoid bundling into a mechanical refactor commit

- Changing `LinkedHashMap` to `HashMap` or `TreeMap`: can alter ordering and key comparison semantics.
- Changing `ArrayList` to `List.of(...)`: can alter list mutability and `null` acceptance.
- Changing constructor `new ArrayList<>(existing)` to `new ArrayList<>()`: loses copying data from `existing`.
- Changing `new HashMap<>(capacity)` to `new HashMap<>()`: alters initial capacity configuration.
- Changing parameter, return, or field types just to drop long generics: can alter what other modules are allowed to compile.
- Adding `Collections.unmodifiableMap` in the same pass: alters whether `put` can be called through the wrapper.

Such changes may have valid design reasons of their own, but they must not be treated as automatic consequences of diamond.

## 6. Testing Compile-Time Contracts: Positive and Negative Cases

A generic declaration refactor must keep **accepting rightly typed data and rejecting wrongly typed data**. For example:

```java
Map<String, List<Integer>> typed = new LinkedHashMap<>();
List<Integer> scores = new ArrayList<>();
scores.add(5);
typed.put("group", scores);
```

This snippet inside a method is valid. Writing `scores.add("text");` is rejected by the compiler because `scores` is `List<Integer>`.

To test errors yourself, create `BadCase.java` with exactly **one** intentionally invalid case:

```java
import java.util.ArrayList;
import java.util.List;

public final class BadCase {
    public static void main(String[] args) {
        List<Integer> values = new ArrayList<>();
        values.add("text"); // INTENTIONALLY WRONG: String is not Integer
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BadCase.java
```

Expected result: compilation **FAILS** (non-zero exit code), producing no runnable output from this compilation. The exact diagnostic message varies by JDK; the meaning is that `String` cannot be passed to `List<Integer>.`

You can test each of the following invalid lines inside an appropriate verification class, **one line at a time**:

| Case that must fail compilation | Reason |
| --- | --- |
| `List<Integer> v = new ArrayList<>(); v.add("text");` | Generics reject `String` where `Integer` is expected |
| `Map<String, List<Integer>> m = new LinkedHashMap<>(); m.put("x", new ArrayList<String>());` | Value `List<String>` is incompatible with `List<Integer>` |
| `Map<String, List<Integer>> m = new LinkedHashMap<String, List<String>>();` | Explicit type arguments on the map conflict with the contract on the left |
| `List<Integer> a = new ArrayList<>(); List<String> b = a;` | `List<Integer>` does not automatically convert to `List<String>` |

In every case, the compiler must report an error at compile time; this is **negative evidence** that the type contract remains protected. To compare before and after accurately, apply each test to both versions and confirm both are rejected.

### Why doesn't diamond "turn generics into Object"?

On the line:

```java
Map<String, List<Integer>> m = new LinkedHashMap<>();
```

The compiler infers appropriate type arguments for the constructor call. Variable `m` still has declared type `Map<String, List<Integer>>`, so operations on `m` are still checked against that type.

Nor does `<>` preserve full generic info at runtime. Java uses **type erasure** for most generics; you cannot rely on `getClass()` to inspect `String` and `Integer` as runtime-retained type arguments. Contracts are verified through declared types, the compiler, API signatures, and behavioral tests—not by expecting `LinkedHashMap.class` to carry all generic parameters.

## 7. Watch Out for `var` When Refactoring Modern Java Code

Since Java 10, `var` enables local variable type inference. This is a **different** feature from diamond. When shortening long declarations, do not simultaneously replace:

```java
Map<String, List<Integer>> report = new LinkedHashMap<>();
```

with:

```java
var report = new LinkedHashMap<>();
```

and assume the compiler still infers `Map<String, List<Integer>>`.

In the second example, without any other context constraining type arguments, `new LinkedHashMap<>()` is inferred broadly, resulting in a concrete variable type equivalent to `LinkedHashMap<Object, Object>`. That no longer expresses the `String` → `List<Integer>` contract on the local variable. `var` also makes the variable's static type the concrete implementation rather than the `Map` interface as originally declared.

Intentionally invalid example to catch the type change:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class VarContextFailure {
    public static void main(String[] args) {
        var values = new LinkedHashMap<>();
        Map<String, List<Integer>> typed = values;
    }
}
```

With `javac --release 17 VarContextFailure.java`, the program **does not compile**, because `LinkedHashMap<Object, Object>` cannot be assigned to `Map<String, List<Integer>>`. This demonstrates that merely looking at `new LinkedHashMap<>()` as identical is insufficient: the declaration context determines the inferred type.

If you want to use `var` and genuinely need explicit type arguments, keep the type arguments on the initializer expression:

```java
var report = new LinkedHashMap<String, List<Integer>>();
```

However, that is a **separate** choice about style and the variable's static type, not a minimal diamond refactor. When the goal is keeping the type contract easy to see, keeping the explicit left-hand declaration is usually clearer.

## 8. Checking Constructor Calls and API Context

Type inference is the compiler's job. When refactoring `new` expressions with constructor arguments or complex generic APIs, check additionally:

1. **Constructor parameters are preserved:** `new ArrayList<Integer>(existingList)` creates a copy; `new ArrayList<>(existingList)` still passes the same argument.
2. **Overload/method binding intent is unchanged:** when overloaded methods or generic bounds are complex, do not eyeball type inference; compile and verify the exact API call resolved.
3. **Generic constructor type arguments differ from class type arguments:** `<>` infers the generic class's type arguments; it is not a shorthand that arbitrarily replaces all method or constructor type parameters.
4. **Public signatures remain identical:** if clients call `getScores()` expecting `Map<String, List<Integer>>`, keep the parameter/return types intact. The goal is removing duplication inside method bodies.
5. **Compiler warnings:** when changes touch raw types, inspect warnings with `javac -Xlint:unchecked`. Proper diamond usage helps eliminate unchecked conversions caused by raw constructors.
6. **Performance:** diamond is not an algorithmic or memory optimization; it does not make maps/lists faster. If performance matters, benchmark separately rather than attributing it to syntax.

### Correct replacement preserving constructor arguments

```java
List<Integer> copy = new ArrayList<Integer>(original);
// After:
List<Integer> copy = new ArrayList<>(original);
```

These are **two alternatives** in a scope where `original` of type `List<Integer>` already exists; do not declare both with the same name `copy`. Both expressions pass `original` to the copy constructor, preserving the behavior of creating a new list containing the source elements. Switching to `new ArrayList<>()` would change behavior.

### Do not alter nullable/thread-safety contracts for shorter code

If callers may invoke `put(null, ...)` or mutate the map, switching to another implementation or wrapper can break the contract. Likewise, diamond does not magically make `ArrayList` or `LinkedHashMap` thread-safe. When data is shared across threads, evaluate synchronization and concurrency policies separately rather than treating generic shortening as a fix for race conditions.

## 9. Low-Risk Refactoring Workflow in a Codebase

Carry out each batch of changes in order:

1. **Read declarations and callers:** note declared types, concrete classes, constructor arguments, expected data types, and dependents on the result.
2. **Capture a snapshot of required behavior:** e.g., entry list, iteration order, mutability, exception or null handling, and assignability to current APIs.
3. **Shorten only redundant type arguments:** replace `new SomeType<A, B>()` with `new SomeType<>()` where the compiler has enough context; keep everything else untouched.
4. **Compile:** run the existing build/tests; for standalone verification, use Java 17+ files and `javac --release 17`.
5. **Compare type checks:** add or verify negative mistyped cases still FAIL; inspect raw/unchecked warnings to confirm the contract was not weakened.
6. **Compare behavior:** before/after data, ordering, collection classes, and updates remain correct. Test empty inputs, nested data, and order-sensitive cases.
7. **Review the diff:** changes should consist only of shortened type arguments; if implementation or API changes exist, split them into separately justified changes.

### Minimum verification matrix

| Criterion | Before | After | Evidence to gather |
| --- | --- | --- | --- |
| Public type | `Map<String, List<Integer>>` | Unchanged | Method/field signatures and caller code compile |
| Type safety | Rejects `List<String>` values | Unchanged | Negative compile case |
| Implementation | `LinkedHashMap` | `LinkedHashMap` | Inspect constructor and `getClass()` |
| Iteration order | Insertion order | Insertion order | Two keys `core` and `api` appear in order |
| Contents | `core=[7,9]`, `api=[8]` | Unchanged | `Map.equals`/test output |
| Mutability | Can append to `ArrayList` | Unchanged | Test `add(10)` |
| Constructor args | Unchanged | Unchanged | Diff review and copy/config tests |
| Runtime cost | Not an optimization | Not an optimization | No new performance assumptions |

## 10. Common Mistakes

- **Deleting `<>` too:** `new ArrayList()` is a raw constructor, unlike `new ArrayList<>()`. It can lose compile-time guarantees and emit unchecked warnings.
- **Shortening the left-hand type as well:** changing `Map<String, List<Integer>>` to `Map` or `Map<String, Object>` alters the contract; the compiler will not silently preserve the original intent.
- **Changing implementation during refactor:** `LinkedHashMap` to `HashMap` can change ordering; code still compiles, so behavior must be tested.
- **Dropping constructor args:** changing `new ArrayList<>(existing)` to `new ArrayList<>()` loses the copied contents.
- **Assuming generics are checked at runtime:** most type argument information is erased; contracts must be verified via declared types, the compiler, and tests.
- **Using `var` with diamond lacking a narrow target:** can infer broad types like `LinkedHashMap<Object, Object>`; inspect the inferred result, not just code brevity.
- **Confusing diamond with wildcards:** `<>` in `new` asks the compiler to infer type arguments; `<?>` is a wildcard in generic types with a different meaning. Never replace `<>` with `<?>` in a constructor call.
- **Expecting performance gains:** diamond improves source readability and maintainability without altering algorithms or implementations.
- **Relying on single-case output tests:** an example may print the same output even if ordering, mutability, or signatures changed. Write tests covering the contracts callers actually rely on.

## 11. Self-Practice and Self-Assessment

**Exercise 1 — Shortening declarations:** Rewrite the snippet below using diamond without changing any declared type, implementation, or constructor arguments:

```java
Map<String, List<Integer>> topics =
        new LinkedHashMap<String, List<Integer>>();
List<Integer> points = new ArrayList<Integer>();
topics.put("java", points);
```

Shortened solution:

```java
Map<String, List<Integer>> topics = new LinkedHashMap<>();
List<Integer> points = new ArrayList<>();
topics.put("java", points);
```

**Exercise 2 — Spotting unsafe changes:** Why is replacing `new LinkedHashMap<String, List<Integer>>()` with `new HashMap<>()` not a pure diamond refactor? Write an insertion-order test with two keys.

**Exercise 3 — Negative type-check case:** Add `points.add("bad");` to the Exercise 1 solution. Explain at which step the compiler rejects it and why `<>` does not make `points` lose its `Integer` constraint.

**Exercise 4 — Copy constructor:** Preserve copy behavior when converting `new ArrayList<Integer>(source)` to diamond. Write a test that modifies the new list without modifying the source list.

**Exercise 5 — `var`:** Why is `var map = new LinkedHashMap<>();` not statically equivalent to `Map<String, List<Integer>> map = new LinkedHashMap<>();`? Which style communicates the type contract more clearly in code reviewed by multiple people?

### Pre-merge checklist

- [ ] Only repeated constructor type arguments are replaced with `<>`; concrete classes and constructor arguments are unchanged.
- [ ] Important field, parameter, local, and return types remain unchanged when the goal is a contract-preserving refactor.
- [ ] No new raw types or unchecked conversions are introduced.
- [ ] Build/tests pass on the project's JDK; valid-type cases still PASS and mistyped cases still FAIL.
- [ ] Non-generic properties such as iteration order, null handling, mutability, aliasing, and concurrency are verified where required.
- [ ] No simultaneous switches to `var`, different collections, or new wrappers without separate impact evaluation.
- [ ] Diff is small and easy to inspect, with clear justification for any change beyond applying diamond.

## Official References

- [Java Language Specification 17 — Class Instance Creation Expressions, `15.9](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.9): definition of `new` syntax with diamond and type argument inference.
- [Java Language Specification 17 — Type Inference, Chapter 18](https://docs.oracle.com/javase/specs/jls/se17/html/jls-18.html): the compiler's type inference mechanism.
- [Java Language Specification 17 — Parameterized Types, `4.5](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.5): generic contracts and parameterized types.
- [Oracle Java Tutorials — Type Inference and Diamond](https://docs.oracle.com/javase/tutorial/java/generics/genTypeInference.html): type argument inference and diamond concepts introduced in Java 7.

**Takeaway:** Diamond `<>` is a way to omit repeated type arguments **so the compiler infers them from context**, not a tool for changing generic contracts or swapping implementations. A good refactor produces shorter code **while** keeping callers, compile-time checks, constructors, ordering, data, and critical behavior intact.
