# Evaluating Type Errors When Replacing Explicit Declarations with `var` (Java 10+)

## 1. Goal: Replacing a Declaration Type Can Change Inference Semantics

In Java 10 and later, `var` lets the compiler infer **the static type of a local variable** from its initializer expression. However, changing:

```java
List<String> names = new ArrayList<>();
```

to:

```java
var names = new ArrayList<>();
```

**is not necessarily an equivalent replacement**. In the first declaration, the left-hand side supplies the target type `List<String>` so the diamond operator `<>` infers `String`. In the second declaration, `var` provides no such target type; the `new ArrayList<>()` constructor has no arguments and typically results in **`ArrayList<Object>`**. Thus both the declared type **and** the element type change.

Points to grasp:

- `var` **is not dynamic typing**. The variable still has a fixed static type at compile time.
- An explicit type on the left can pass a **target type** to the right-hand expression, which is especially helpful for generic methods, diamond, lambdas, and method references.
- When replaced with `var`, the initializer is evaluated as a **standalone expression**: the inferred type may differ, later code may fail to compile, or it may still compile with weakened type checking.
- `var` infers the type from the initializer **once**. Subsequent `add` calls, reassignments, or method calls do not cause the compiler to re-infer generic types.
- If the initializer already carries sufficient type information, `var` can be completely valid and readable.

This lesson focuses on the **"var and generics"** category: how to spot type errors when converting explicit declarations to `var`, why errors arise, how to fix them, and a review/refactor workflow. The described rules still apply on modern Java.

## 2. Three Things to Separate Before Reviewing

### 2.1. Declared type of the variable

```java
List<String> a = new ArrayList<>();
var b = new ArrayList<String>();
```

- `a` has static type `List<String>` because that type is explicitly written on the left.
- `b` has static type `ArrayList<String>` because that is the type of the object creation expression.

Both variables hold `ArrayList<String>`-compatible objects, yet **their static types are not identical**. For instance, `a` can be reassigned to `new LinkedList<String>()`; `b` cannot, because `LinkedList<String>` is not a subtype of `ArrayList<String>`.

### 2.2. Generic type argument inference

```java
List<String> a = new ArrayList<>(); // diamond receives target type List<String>
var b = new ArrayList<>();          // no target type; ArrayList<Object>
var c = new ArrayList<String>();    // ArrayList<String>
```

Type inference for the **variable** (`var`) and type inference for **generic type arguments** (`<>`) are two related yet distinct mechanisms. Changing the left-hand declaration can remove information that the generic mechanism needs.

### 2.3. Element types and runtime behavior

```java
var values = new ArrayList<>(); // ArrayList<Object>
values.add("Lan");
values.add(42);
```

This snippet compiles: `Object` accepts both `String` and `Integer`. However, if the application wants a `List<String>`, compiling cleanly **does not mean the refactor is correct**. You may inadvertently loosen the type contract, leading to errors where data is retrieved or passed to other APIs.

**How to evaluate:** do not ask only "does it compile?", but determine **the static type before/after**, **the generic type before/after**, **affected assignments/calls**, and **the domain contract to preserve**.

## 3. Why Can Replacing an Explicit Type with `var` Cause Errors?

Java Language Specification §14.4 specifies: when declaring with `var`, the variable's type is determined from **the type of the initializer treated as not in an assignment context**, i.e., a standalone expression. In contrast, the right-hand expression of an explicitly typed declaration is sometimes assisted by the target type on the left.

Diagram:

```text
Explicit declaration:
List<String> xs = new ArrayList<>();
        |                  |
        +-- target type ---+--> diamond infers String
=> xs: List<String>

Declaration with var:
var xs = new ArrayList<>();
              |
              +-- inferred solely from no-arg constructor
=> xs: ArrayList<Object>
```

After the replacement:

1. The compiler checks the initializer expression using generic, overload, and target-typing rules.
2. The compiler infers the static type for the `var` variable from that result.
3. The compiler checks statements using the variable against the **new type**.
4. If the new type is incompatible, a previously valid spot may error; if the new type is broader, an error may surface further downstream or be masked.

**There is no backward inference from later lines:**

```java
var names = new ArrayList<>(); // ArrayList<Object>
names.add("A");                 // does not turn names into ArrayList<String>
names.add("B");                 // still ArrayList<Object>
```

## 4. Classifying Refactor Outcomes

| Category | Example Replacement | What Happens | How to Evaluate |
| --- | --- | --- | --- |
| Type-safe when context suffices | `String name = "Lan";` → `var name = "Lan";` | `name` remains `String`. | Check variable name, clarity, and all call sites. |
| Still compiles yet changes declared class | `List<String> xs = new ArrayList<>();` → `var xs = new ArrayList<String>();` | `List<String>` → `ArrayList<String>`. | Check implementation reassignments, overloads, and interface boundaries. |
| Still compiles yet broadens generics | `List<String> xs = new ArrayList<>();` → `var xs = new ArrayList<>();` | Can become `ArrayList<Object>`. | Risk of losing element type checks. |
| Compile error on a later line | `List<String> xs = new ArrayList<>(); String s = xs.get(0);` → `var xs = new ArrayList<>(); String s = xs.get(0);` | `get(0)` has type `Object`; cannot assign to `String`. | Keep `String` via type witness/explicit constructor or keep old declaration. |
| Error right at the initializer | `Predicate<String> p = s -> s.isBlank();` → `var p = s -> s.isBlank();` | Lambda has no target type. | Keep explicit functional interface. |
| Different behavior while still compiling | `Collection<String> xs = new ArrayList<>();` → `var xs = new ArrayList<String>();` | Chosen overload may change as static type changes. | Check overloads and behavioral tests. |
| Preserves true type | `List<String> xs = List.of("Lan");` → `var xs = List.of("Lan");` | Both static types are `List<String>`. | Safe to use `var` if initializer is clear enough. |

Do not lump together **compile errors**, **unwanted type changes**, **unchecked/raw-type warnings**, and **runtime behavior differences**. Each category requires its own handling.

## 5. Most Common Error: Losing Target Type with Diamond `<>`

### 5.1. `ArrayList` with no element type clues

Before:

```java
List<String> names = new ArrayList<>();
names.add("An");
String first = names.get(0); // Valid: String
```

After mechanical replacement:

```java
var names = new ArrayList<>(); // ArrayList<Object>
names.add("An");
// String first = names.get(0); // ERROR: Object cannot be assigned to String
```

Diagnosis: `get` is not broken. The element type changed from `String` to `Object` right at the `names` declaration.

Valid fixes:

```java
List<String> names = new ArrayList<>();   // Preserves interface + target typing
var names2 = new ArrayList<String>();     // Preserves String generic, variable type ArrayList<String>
```

Choose the first option if you want to express the `List<String>` contract; choose the second if both the concrete type and the variable's purpose are clear.

### 5.2. Collections with two type parameters

```java
Map<String, Integer> counts = new HashMap<>();
```

If changed to:

```java
var counts = new HashMap<>(); // HashMap<Object,Object>
```

both key and value types can be inferred as `Object`. For example:

```java
counts.put("apples", 3);
counts.put(100, "wrong kind"); // Can compile; violates original contract
```

Intentional fix:

```java
var counts = new HashMap<String, Integer>();
```

Note: on a `Map<String,Integer>`, the `get` call's key parameter accepts `Object` per the `Map` API, so do not rely solely on `get(100)` to test key type safety. Check `put`, `entrySet`, `getOrDefault`, return types, and APIs consuming the map.

### 5.3. Diamond does not always infer `Object`

```java
var names = new ArrayList<>(List.of("An", "Lan")); // ArrayList<String>
```

The constructor receives a `Collection<String>`, so there is information to infer the type parameter. Conversely, `new ArrayList<>()` has no arguments and no target type, so `Object` is the usual outcome.

**Principle:** examine **the entire initializer expression**, especially constructor arguments, rather than applying a blanket rule that "`var` + `<>` is always an error".

## 6. Generic Factory Methods: Callable Yet Returning a Different Type

Java has many generic methods whose type parameters are partly determined by the **target type**.

### 6.1. `Collections.emptyList()`

Before:

```java
List<String> names = Collections.emptyList();
String first = names.isEmpty() ? "none" : names.get(0);
```

After:

```java
var names = Collections.emptyList(); // List<Object>
// String first = names.isEmpty() ? "none" : names.get(0);
// May fail type check: get branch returns Object, conditional expression does not yield String
```

How to preserve the type:

```java
var names = Collections.<String>emptyList(); // List<String>
```

or keep `List<String> names = Collections.emptyList();` to clearly express intent.

### 6.2. Empty `List.of()`, `Set.of()`, `Map.of()`

```java
List<String> emptyNames = List.of();
var emptyUnknown = List.of();         // List<Object>
var emptyStrings = List.<String>of(); // List<String>

Map<String, Integer> emptyCounts = Map.of();
var emptyMap = Map.of();                      // Map<Object,Object>
var typedMap = Map.<String, Integer>of();     // Map<String,Integer>
```

Factories with no arguments leave **generic arguments with no inference clues from input values**. Explicit declarations or type witnesses ensure the desired type is conveyed.

Conversely:

```java
var names = List.of("An", "Lan");     // List<String>
var counts = Map.of("An", 1);         // Map<String,Integer>
```

Initializers with clear arguments usually retain generic information when converted to `var`.

### 6.3. `Optional.empty()`

```java
Optional<String> maybeName = Optional.empty(); // Optional<String>
var maybeOther = Optional.empty();               // Optional<Object>
var maybeString = Optional.<String>empty();      // Optional<String>
```

Visible impact:

```java
String first = maybeName.orElse("fallback"); // Valid
// String second = maybeOther.orElse("fallback"); // ERROR: result is Object
String third = maybeString.orElse("fallback"); // Valid
```

**Remember:** if a generic method lacks enough arguments to determine its type, losing the target type on the left often widens the inferred type beyond what was intended.

## 7. Losing Target Type Prevents Lambdas and Method References from Compiling

A bare lambda or method reference **needs** a functional interface as its target type.

Valid:

```java
Predicate<String> isBlank = s -> s.isBlank();
Function<String, Integer> length = String::length;
```

Invalid when converted directly:

```java
// var isBlank = s -> s.isBlank();   // ERROR: missing target type
// var length = String::length;      // ERROR: missing target type
```

Even with the `=` sign, the compiler cannot infer a functional interface from a standalone lambda or method reference. The best option when the function type matters is to **keep the explicit type**.

You can use a cast to produce a typed expression:

```java
var isBlank = (Predicate<String>) (s -> s.isBlank());
```

yet this is usually less readable than `Predicate<String> isBlank = ...`. Do not treat casting as the default refactoring approach.

**Distinction:** `var` for **lambda parameters** (since Java 11), such as `(var s) -> s.isBlank()` inside an expression that already has a target functional interface, is a separate mechanism. It does not make `var predicate = s -> ...` valid.

## 8. Changing the Declared Class Can Invalidate Reassignments

Even when you have preserved the `String` parameter, the variable's type may be narrower than the original explicit type.

```java
List<String> names = new ArrayList<>();
names = new LinkedList<>(); // Valid: List<String>
```

Replaced with:

```java
var names = new ArrayList<String>(); // ArrayList<String>
// names = new LinkedList<String>();  // ERROR: LinkedList<String> is not ArrayList<String>
```

This is an **error due to the concrete declared type**; it differs from the `ArrayList<Object>` error in Section 5. When switching implementations is needed, keep a variable declared with an appropriate interface or supertype.

Another case:

```java
List<? extends Number> numbers = new ArrayList<Integer>();
numbers = new ArrayList<Double>(); // Valid: declared type List<? extends Number>
```

If replaced with:

```java
var numbers = new ArrayList<Integer>(); // ArrayList<Integer>
// numbers = new ArrayList<Double>();    // ERROR: not the same generic type
```

Here the `var` variable holds **`ArrayList<Integer>`** and does not infer a `? extends Number` wildcard from later assignments. A wildcard in an explicit declaration is part of a contract that `var` does not guess on its own.

**Further evaluation:** `List<? extends Number>` only guarantees reading elements as `Number`; normally you cannot arbitrarily `add` `Integer`/`Double` values because the actual element type could be a different subtype. Avoid using wildcards expecting unrestricted list modification.

## 9. Overloads: Code Still Compiles Yet Behavior May Change

Java selects overloaded methods by **static type at the call site**.

Suppose you have:

```java
static String inspect(Collection<?> items) { return "collection"; }
static String inspect(List<?> items) { return "list"; }
```

With the declaration:

```java
Collection<String> items = new ArrayList<>();
System.out.println(inspect(items)); // selects inspect(Collection<?>)
```

If the declaration line is changed to:

```java
var items = new ArrayList<String>();
System.out.println(inspect(items)); // selects inspect(List<?>)
```

The `inspect(items)` call itself did not change, yet the static type of `items` changed from `Collection<String>` to `ArrayList<String>`. `inspect(List<?>)` is more specific than `inspect(Collection<?>)`, so it may be selected instead.

This is a **silent behavior-change risk**, not necessarily a compile error. Therefore, reviewing a refactor to `var` must check places where the variable is passed to overloaded APIs. Do not rely on the runtime class to predict overload selection: overload selection happens at compile time.

## 10. Raw Types, Unchecked Warnings, and Generic Type Safety

### 10.1. `var` does not automatically fix raw types

```java
List<String> names = new ArrayList(); // Raw ArrayList, unchecked warning
```

Changed to:

```java
var names = new ArrayList(); // Raw ArrayList type; generic type safety is lost
```

It is not that `var` is "wrong", rather the initializer used a **raw type**. This remains discouraged in modern Java code whenever full generics can be written.

Fix:

```java
var names = new ArrayList<String>(); // ArrayList<String>
```

or:

```java
List<String> names = new ArrayList<>();
```

Run `javac -Xlint:unchecked` if raw types or unchecked conversions are suspected; those warnings can pinpoint where type guarantees were lost.

### 10.2. Losing generics can cause errors to surface later

```java
var values = new ArrayList<>(); // ArrayList<Object>
values.add("An");
values.add(15);
Object value = values.get(1);    // Valid, yet output is not guaranteed to be String
```

If later a developer casts:

```java
// String name = (String) values.get(1); // Compiles yet can throw ClassCastException
```

This is a **runtime risk due to an invalid cast**. Do not fix an `Object` → `String` static type error with an arbitrary cast; fix **the source of generic inference**.

### 10.3. Element type may be tight enough yet variable class differs

```java
var names = new ArrayList<>(List.of("An")); // ArrayList<String>
```

The `String` element type is preserved, yet the variable's type is still **`ArrayList<String>`**, not `List<String>`. Checking only the element type is insufficient when interface boundaries matter.

## 11. Other Subtle Differences

### 11.1. Generic invariance does not disappear

`List<Integer>` **is not** a subtype of `List<Number>`, even though `Integer` is a subtype of `Number`.

```java
List<Number> numbers = new ArrayList<>();
numbers.add(1);
numbers.add(2.5);
```

Cannot be replaced with:

```java
var numbers = new ArrayList<Integer>();
numbers.add(1);
// numbers.add(2.5); // ERROR: element must be Integer
```

If the goal is to hold multiple subtypes of `Number`, keep `List<Number>` or initialize with `new ArrayList<Number>()` as intended.

### 11.2. Method return type, not the internal runtime class

```java
static List<String> loadNames() {
    return new ArrayList<>(List.of("An"));
}
```

`var names = loadNames();` has type `List<String>`. Even though the method currently returns an `ArrayList` object internally, it **does not** make the variable's type `ArrayList<String>`. This case is generally safer with `var`, because the method signature already locks down the contract.

If the `loadNames()` initializer is replaced with `new ArrayList<String>()`, then the **inferred type** can change to `ArrayList<String>`; all usages must be re-evaluated.

### 11.3. Anonymous class types can be inferred

```java
Object holder = new Object() {
    int answer() { return 42; }
};
// holder.answer(); // ERROR: static type of holder is Object
```

Replaced with:

```java
var holder = new Object() {
    int answer() { return 42; }
};
int x = holder.answer(); // Valid: var can infer the anonymous class type
```

This is a case where `var` can infer a type that is hard or impossible to name explicitly. While valid, consider clarity and variable scope; do not assume `var` is a syntactic replacement that always preserves the exact same available API.

### 11.4. Intersections and wildcards/captures

When an initializer involves wildcards, intersection types, or capture conversion, the inferred type can be **more complex than `Object`**. Java applies type projection rules so synthetic capture type variables do not leak beyond their valid scope. Do not assume by eye that all complex generics collapse to `Object`. Inspect the actual type in the IDE or verify with `javac` and API contracts.

## 12. Standalone Runnable Java 17+ Example: Detecting Type Changes

Create a file **`VarGenericReviewDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public class VarGenericReviewDemo {
    static String inspect(Collection<?> values) {
        return "collection";
    }

    static String inspect(List<?> values) {
        return "list";
    }

    static List<String> loadNames() {
        return new ArrayList<>(List.of("Mai"));
    }

    public static void main(String[] args) {
        List<String> explicit = new ArrayList<>();
        explicit.add("Lan");
        String first = explicit.get(0);

        var unconstrained = new ArrayList<>(); // ArrayList<Object>
        unconstrained.add("Lan");
        unconstrained.add(42);

        var typed = new ArrayList<String>();
        typed.add("An");

        List<String> emptyExplicit = Collections.emptyList();
        var emptyInferred = Collections.emptyList(); // List<Object>
        var emptyTyped = Collections.<String>emptyList();

        var optionalUnconstrained = Optional.empty(); // Optional<Object>
        var optionalTyped = Optional.<String>empty();

        Collection<String> asCollection = new ArrayList<>(List.of("X"));
        var asConcrete = new ArrayList<String>(List.of("X"));

        List<String> changeable = new ArrayList<>();
        changeable = new LinkedList<>(List.of("Binh"));

        var viaMethod = loadNames(); // List<String>
        viaMethod = new LinkedList<>(List.of("Hoa"));

        var map = Map.of("Lan", 1); // Map<String,Integer>

        System.out.println("first=" + first);
        System.out.println("unconstrained=" + unconstrained);
        System.out.println("typed=" + typed);
        System.out.println("emptyExplicit=" + emptyExplicit.size());
        System.out.println("emptyInferred=" + emptyInferred.size());
        System.out.println("emptyTyped=" + emptyTyped.size());
        System.out.println("optionalUnconstrained=" + optionalUnconstrained.isEmpty());
        System.out.println("optionalTyped=" + optionalTyped.isEmpty());
        System.out.println("overloadExplicit=" + inspect(asCollection));
        System.out.println("overloadVar=" + inspect(asConcrete));
        System.out.println("changeable=" + changeable);
        System.out.println("viaMethod=" + viaMethod);
        System.out.println("map=" + map.get("Lan"));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 VarGenericReviewDemo.java
java VarGenericReviewDemo
```

Exact expected stdout:

```text
first=Lan
unconstrained=[Lan, 42]
typed=[An]
emptyExplicit=0
emptyInferred=0
emptyTyped=0
optionalUnconstrained=true
optionalTyped=true
overloadExplicit=collection
overloadVar=list
changeable=[Binh]
viaMethod=[Hoa]
map=1
```

**Explanation:**

1. `explicit` has type `List<String>` and `get` returns `String`; `unconstrained` is `ArrayList<Object>` so it holds both strings and numbers.
2. `typed` uses a constructor explicitly specifying `String`; the compiler ensures an `Integer` cannot be added directly to it.
3. `emptyExplicit` and `emptyTyped` are `List<String>`; `emptyInferred` is `List<Object>`. All sizes are 0, so **stdout alone is insufficient to prove types**; you must inspect the declarations and compile-time checks.
4. `optionalUnconstrained` has type `Optional<Object>`, whereas `optionalTyped` is `Optional<String>`.
5. `inspect(asCollection)` and `inspect(asConcrete)` select different overloads because the static types of the arguments differ.
6. `changeable` and `viaMethod` both have type `List<String>`, so reassigning `LinkedList<String>` is valid.
7. `Map.of("Lan", 1)` has arguments determining both key type and value type.

In this program there is no iteration over collections/maps with unguaranteed ordering. The map print line reads a value by a specific key, so stdout is deterministic.

## 13. Compile Error Examples to Recognize

These snippets **intentionally do not compile** when used as written; test them separately and do not insert them directly into the runnable program in Section 12.

### Error A: `Object` instead of `String`

```java
var names = new ArrayList<>();
names.add("An");
String first = names.get(0); // incompatible types: Object cannot be converted to String
```

**Fix:** `var names = new ArrayList<String>();` or `List<String> names = new ArrayList<>();`.

### Error B: generic factory method missing target type

```java
var names = Collections.emptyList();
String name = names.get(0); // Object cannot be assigned to String
```

**Fix:** `var names = Collections.<String>emptyList();`; note that `get(0)` on an empty list would throw `IndexOutOfBoundsException` **if execution reached it**, so the example only illustrates the type error and requires adding elements or checking emptiness in application code.

### Error C: two implementations of the same interface

```java
var names = new ArrayList<String>();
names = new LinkedList<String>(); // incompatible types
```

**Fix:** `List<String> names = new ArrayList<>();`.

### Error D: lost function type

```java
var check = s -> s.isEmpty(); // lambda needs a target type
```

**Fix:** `Predicate<String> check = s -> s.isEmpty();` (with `import java.util.function.Predicate`).

### Error E: raw type and unchecked cast

```java
var names = new ArrayList(); // raw ArrayList
names.add(7);
String name = (String) names.get(0); // can throw ClassCastException at runtime
```

**Fix:** use proper generics at the constructor/declaration; avoid blind casts to patch the aftermath.

## 14. Review Workflow When Converting Explicit Declarations to `var`

### Step 1: Note the original static and generic types

For example: `Map<String, List<Integer>> data = ...;`. Identify every layer—`String`, `List<Integer>`, interfaces, and wildcards; do not just note "Map".

### Step 2: Compute the initializer's type without an explicit left-hand side

Ask: Does diamond `<>` still have enough info from constructor arguments? Does the generic method have value parameters or a type witness? Where do lambdas/method references get their target type?

### Step 3: Compare both outer and inner types

`List<String>` differs from `ArrayList<String>` in the outer type; `ArrayList<String>` differs from `ArrayList<Object>` in the element type. Both changes matter.

### Step 4: Inspect every usage site

Focus on:

- `get`, `iterator`, `stream`, `map`, `orElse`, and places receiving generic values.
- `add`, `put`, `set`, and places inserting new data into the collection.
- Reassignments `ArrayList` ↔ `LinkedList`, changing implementer types.
- Overload calls with interface vs. concrete class parameters.
- Method references/lambdas, no-arg generic factories.
- Casts, unchecked warnings, and spots that could throw `ClassCastException`.

### Step 5: Compile, enable warnings, and run meaningful tests

For example:

```bash
javac --release 17 -Xlint:unchecked VarGenericReviewDemo.java
java VarGenericReviewDemo
```

For multi-module projects, run builds/tests using the actual tooling (Maven, Gradle, or project pipeline). Type errors are caught early by the compiler, whereas overload changes or "lost generic guardrails" need behavioral tests and intent review.

### Step 6: Keep `var` only when the benefit is clear

Some cases worth keeping:

```java
var result = List.of("An", "Lan");        // List<String>
var names = new ArrayList<String>();     // ArrayList<String>
var count = names.size();                // int
```

Some cases where explicit types should be kept:

```java
List<String> names = new ArrayList<>();            // Keeps interface/target typing
Map<String, Integer> counts = new HashMap<>();     // Keeps generic types for both key and value
Predicate<String> predicate = s -> s.isBlank();    // Lambda has target type
List<? extends Number> numbers = new ArrayList<Integer>(); // Keeps meaningful wildcard
```

There is no rule to "use `var` everywhere" or "ban `var` with generics". Choose the syntax that **preserves the type contract, compile-time safety, and code readability**.

## 15. Self-Check Practice

Each question below is **an independent scenario**; if multiple choices share the same variable name, they replace one another rather than sitting in the same block.

**Question 1.** `List<String> words = new ArrayList<>();` is changed to `var words = new ArrayList<>();`. What two things changed about the type?

**Question 2.** Is `var words = new ArrayList<>(List.of("A"));` necessarily `ArrayList<Object>`? Why?

**Question 3.** `Optional<String> value = Optional.empty();` is changed to `var value = Optional.empty();`. What is the new type and how do you fix it?

**Question 4.** Why is `Predicate<String> p = s -> s.isBlank();` valid while `var p = s -> s.isBlank();` is invalid?

**Question 5.** Is `List<String> xs = new ArrayList<>(); xs = new LinkedList<>();` still valid when converted to `var xs = new ArrayList<String>(); xs = new LinkedList<>();`?

**Question 6.** Why can `Collection<String> xs = new ArrayList<>(); inspect(xs);` and `var xs = new ArrayList<String>(); inspect(xs);` print different results when overloads `inspect(Collection<?>)` and `inspect(List<?>)` exist?

**Question 7.** Does `var map = new HashMap<>();` guarantee `Map<String,Integer>` when subsequent statements only call `put("A", 1)`?

**Question 8.** When does changing `List<String> names = loadNames();` to `var names = loadNames();` preserve the exact same type?

**Answers and reasoning:**

1. The outer type changed from `List` to `ArrayList` and the element type changed from `String` to `Object`, because the initializer lacked a target type and arguments.
2. No. `List.of("A")` supplies `String` evidence to the constructor, so `ArrayList<String>` is inferred.
3. `Optional<Object>`; use `Optional<String> value = Optional.empty();` or `var value = Optional.<String>empty();`.
4. A lambda needs a target functional interface; `var` provides no target type for a bare lambda.
5. No. `xs` is now `ArrayList<String>`; keep `List<String>` if assigning `LinkedList<String>` is desired.
6. Overload selection happens at compile time by static type: `Collection` in the first version, `ArrayList` (matching the more specific `List` overload) in the second version.
7. No. `HashMap<Object,Object>` does not automatically become `HashMap<String,Integer>` from subsequent `put` calls.
8. When the signature of `loadNames()` is declared to return `List<String>` and the initializer is that call. If the initializer is changed to a concrete class constructor, it must be re-evaluated.

## 16. Summary and Current Applicable Documentation

- Changing **`Type<T> x = initializer;`** to **`var x = initializer;`** can alter the **static type** and lose the **target type** for generic inference.
- **`var x = new ArrayList<>()`** with an empty constructor differs from **`List<String> x = new ArrayList<>()`**; do not assume the compiler reads intent from later lines.
- Two main error groups: **compile errors** (cannot assign `Object` to `String`, missing lambda target type, assigning a different implementation) and **changes that still compile** (generics widened to `Object`, overload shifts, raw types/warnings).
- Ways to stay safe: write **explicit types**, put **type arguments in constructors**, or use **type witnesses** like `Collections.<String>emptyList()`.
- `var` remains useful when the initializer gives a clear type; reviews should check outer type, generic parameters, overloads, mutability, and all usage sites.

Official sources:

1. [Java Language Specification, Java SE 26 — §14.4: Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.4): types inferred with `var` and evaluating the initializer as a standalone expression.
2. [Java Language Specification, Java SE 26 — §15.9: Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.9): diamond and type context.
3. [Java Language Specification, Java SE 26 — §15.12: Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.12): overload selection and invocation types.
4. [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): design rationale of `var` in Java 10.
5. [OpenJDK — Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): evaluating when inferred types help or hinder code readability.
