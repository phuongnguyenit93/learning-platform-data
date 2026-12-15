# Reading Unchecked Warnings and Checking Type Safety in Java Generics

**Context:** Java 7 — Diamond (`<>`). **Topic:** Reading unchecked warnings and checking type safety.  
**Practice environment:** JDK 17+; generics, type erasure, unchecked conversions, and diamond principles still apply in modern Java.

When you write `List<String> names = new ArrayList<>();`, the compiler infers the type argument `String` for the constructor while still enforcing the generic contract. Conversely, when passing through a *raw* `List`, a cast `(List<String>)`, or an API that lost type information, the compiler may emit an **unchecked warning**: *"I do not have enough information to prove this conversion or operation is type-safe."*

An unchecked warning does not mean the program will **definitely** fail at runtime. However, it marks a spot where a bug may surface only later, such as a `ClassCastException` when reading an element. The goal is to **read warnings accurately, locate where type info was lost, restore the type contract or validate data**, rather than simply silencing warnings.

## 1. Distinguish Compile Errors, Warnings, and Runtime Errors

| Situation | What the compiler knows | Result |
| --- | --- | --- |
| `List<String> items = new ArrayList<>();` | Infers `String` from target type | Compiles safely with no unchecked warnings. |
| `items.add(42);` when `items` is `List<String>` | `Integer` does not satisfy `String` | **Compile error**: operation is rejected. |
| `List raw = new ArrayList();` | Element type is omitted due to raw type | May emit **rawtypes warning** if corresponding lint is enabled. |
| `raw.add(42);` | Unknown type parameter on generic call `add(E)` | **Unchecked call warning**. |
| `List<String> assumed = raw;` | Cannot prove every element is `String` | **Unchecked conversion warning**. |
| `(List<String>) unknown` where `unknown` has insufficiently specific type | Type erasure prevents verifying type arguments at runtime | May emit **unchecked cast warning**. |
| `String s = assumed.get(1);` after wrongly typed data slipped in | Compiler trusts the `List<String>` contract, but runtime may contain `Integer` | May throw **ClassCastException** on read. |

**Critical distinction:** a compile error blocks provably ill-typed programs; an unchecked warning says the compiler **cannot prove** the operation is safe; a runtime exception occurs only when an incompatible operation is actually executed. Do not treat "it compiled and didn't crash during a quick run" as proof of type safety.

### 1.1. Raw type warnings and unchecked warnings differ

- `rawtypes`: using a generic type **without providing type arguments**, such as `List raw`, `new ArrayList()`, or `Map map`.
- `unchecked`: a call, conversion, or cast that the compiler **cannot fully verify** against generic type arguments.
- One line of code may trigger a rawtype warning; subsequent lines using that value may trigger additional unchecked warnings. When fixing, trace back to **the first point where type information was lost**.

For example, `new ArrayList<>()` uses **diamond** (since Java 7) and is not a raw constructor. `new ArrayList()` omits the angle brackets and is a **raw constructor**; this is an easy distinction to overlook when reading code.

## 2. Display Full Warnings with `javac`

The JDK provides lint options to display warning locations and categories:

```bash
javac -encoding UTF-8 -Xlint:unchecked -Xlint:rawtypes UncheckedDemo.java
java UncheckedDemo
```

- `-Xlint:unchecked`: prints detailed diagnostics about unchecked generic operations.
- `-Xlint:rawtypes`: reports locations using raw generic types.
- `-encoding UTF-8`: specifies source encoding so commands run consistently across differently configured environments.
- Each diagnostic typically includes **file, location, warning kind, expected type, and actual type** depending on the case. Line numbers and exact wording can vary across JDK versions; rely on the **category** and **flagged expression** rather than memorizing exact compiler prose.

When you only see a message like "uses unchecked or unsafe operations", recompile with `-Xlint:unchecked` to inspect the **specific lines**. Do not rush to add class-level `@SuppressWarnings("unchecked")` to "clean up" the entire project.

### 2.1. Deliberately Triggering Warnings, Then Observing Runtime Failure

Create `UncheckedDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class UncheckedDemo {
    public static void main(String[] args) {
        List raw = new ArrayList();
        raw.add("first");
        raw.add(42);

        List<String> assumed = raw;
        System.out.println(assumed.get(0));

        try {
            String second = assumed.get(1);
            System.out.println(second);
        } catch (ClassCastException ex) {
            System.out.println("caught ClassCastException");
        }
    }
}
```

Run the two commands from the start of Section 2. **Standard output (stdout)** of the program:

```text
first
caught ClassCastException
```

**This is an intentionally unsafe example for learning how to read warnings; do not copy this pattern into production code.** When compiling with lint, look for at least three kinds of locations:

1. `List raw = new ArrayList();`: both declaration and instantiation are raw types; `-Xlint:rawtypes` indicates missing type arguments.
2. `raw.add("first")` and `raw.add(42)`: `add(E)` is invoked on a raw `List`, so the compiler cannot prevent mixing two different element types.
3. `List<String> assumed = raw;`: unchecked conversion from raw `List` to `List<String>`. The program asserts the data consists of strings without **ever checking** the elements.

Because `assumed` is declared as `List<String>`, reading the second element expects a `String`. Java inserts a type check at the point where the object must be converted to `String`; the actual element is `Integer`, throwing `ClassCastException`. Catching the exception in the example lets us observe the error cleanly, **not as a type-safety fix**.

The best approach when your application **creates and owns** the collection is to declare its type from the start:

```java
List<String> names = new ArrayList<>();
names.add("first");
// names.add(42); // Compile error, blocked before runtime.
```

This is an **illustrative snippet inside a method**, assuming `List` and `ArrayList` are imported. Using `<>` lets the compiler infer `String` from the left-hand side instead of creating a raw collection and casting later.

## 3. Why Do Unchecked Warnings Exist? Type Erasure

Java generics rely primarily on **type erasure**. At compile time, the compiler checks `List<String>` and `List<Integer>` against their type contracts, but the `String`/`Integer` information of those two collections **does not exist as two separate runtime classes**.

For example:

```java
List<String> names = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();
System.out.println(names.getClass() == numbers.getClass());
```

This is **illustrative code** inside a method scope with required imports. The result is `true` because both objects are `ArrayList` at runtime. That **does not erase** compiler type checking: generics provide their main value at compile time.

Because of erasure:

- `value instanceof List<?>` is valid because it only checks whether the object is some `List`.
- `value instanceof List<String>` is **invalid**: the JVM cannot verify the `String` type argument of `List` via this check.
- `List.class.isInstance(value)` also verifies only the **`List` class**, not the element type.
- A cast `(List<String>) value` can emit an unchecked warning because `<String>` is not verified at runtime.
- If an external API returns `Object`/raw collection data, turning it safely into `List<String>` requires **checking every element** or having a provably trustworthy source contract.

**Warnings do not vanish merely by using diamond.** Diamond cleans up object creation when the compiler still has type information, but it cannot restore correctness to data that already passed through an untyped channel.

## 4. A Process for Reading an Unchecked Warning

At the location reported in compiler output, proceed step by step:

1. **Identify the expression causing the warning.** Does it belong to `raw type`, `unchecked method invocation`, `unchecked conversion`, `unchecked cast`, or `generic varargs`?
2. **Write down source and target types.** For example, source raw `List`, target `List<String>`; ask "who guarantees every element is actually a String?"
3. **Trace the data source.** Was the collection created locally, returned from a legacy API, obtained via reflection, JSON, plugin, library, or cache? Can the contract be fixed at the source?
4. **Fix the root type first.** Add type arguments to declarations and constructors, replace raw APIs with generic APIs, or represent unknown types with `<?>` to preserve compile-time checks.
5. **If the true type cannot be known upfront:** validate data at the boundary, check every element, build a new properly typed collection, and pass it to the rest of the system.
6. **Re-verify with lint and tests.** Confirm the intended warnings are gone, ill-typed code is rejected by the compiler, and mixed input fails explicitly rather than crashing far from the source.

Do not fix it by blindly treating `Object` as `String` or casting `List<?>` to `List<String>`. Casting here does not recover an erased type argument; it usually just shifts risk elsewhere.

### 4.1. When it can be fixed right at the source

**Before:**

```java
List raw = new ArrayList();
raw.add("alpha");
List<String> items = raw;
```

**After:**

```java
List<String> items = new ArrayList<>();
items.add("alpha");
```

These two illustrative blocks assume they sit inside a method with collections imported. The **after** version restores the contract from creation time, uses diamond, and avoids unchecked conversions.

For `Map`, keep **both key and value types** complete:

```java
Map<String, Integer> counts = new HashMap<>();
counts.put("success", 3);
// counts.put(10, "wrong"); // Blocked at compile time.
```

This is illustrative code assuming `Map` and `HashMap` are imported. `new HashMap<>()` infers `String` and `Integer` simultaneously from the left-hand side type.

### 4.2. When you only know "some list": use `List<?>`

If code **only needs to iterate, count, or log data** without knowing the element type, use `List<?>`:

```java
static int countNonNull(List<?> values) {
    int result = 0;
    for (Object value : values) {
        if (value != null) {
            result++;
        }
    }
    return result;
}
```

This is an illustrative method inside a class importing `List`. The wildcard `?` indicates the element type is **unknown**, while the compiler still guards against invalid additions. Elements can be read as `Object`; you cannot arbitrarily call `values.add("text")` because the list's true runtime type could be `Integer`.

**`List<?>` does not mean "a list guaranteed safe to cast to `List<String>`".** It simply states honestly that type argument information is unavailable. When a list of strings is needed, validate first.

## 5. Fixing at the Data Boundary: Validate Then Create a Typed Copy

When the source is dynamic data or a library returning a `List<?>`, a safe pattern is:

- Accept the object as `List<?>`, without prematurely claiming `List<String>`.
- Check each element in turn to verify it is a `String`.
- Only after every element passes validation, add them to a `List<String>` created with diamond.
- Return a copy so holders of references to the original collection cannot insert wrongly typed data into the validated result.

Create `ValidatedCopyDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ValidatedCopyDemo {
    static List<String> checkedStrings(List<?> source) {
        if (source == null) {
            throw new IllegalArgumentException("list is required");
        }

        List<String> checked = new ArrayList<>();
        for (int i = 0; i < source.size(); i++) {
            Object element = source.get(i);
            if (!(element instanceof String text)) {
                throw new IllegalArgumentException(
                    "element " + i + " is not String"
                );
            }
            checked.add(text);
        }
        return List.copyOf(checked);
    }

    public static void main(String[] args) {
        System.out.println(
            checkedStrings(List.of("alpha", "beta"))
        );

        try {
            checkedStrings(Arrays.asList("alpha", 42));
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 -Xlint:unchecked -Xlint:rawtypes ValidatedCopyDemo.java
java ValidatedCopyDemo
```

**Exact stdout:**

```text
[alpha, beta]
element 1 is not String
```

The crucial detail here is **no unchecked casts**. Every element is verified before entering the `List<String>`. `instanceof String text` is **pattern matching for `instanceof`**, standardized in Java 16; the code runs on JDK 17+. `List.of` (Java 9+) creates an immutable list; `List.copyOf` (Java 10+) returns a list that cannot be modified via normal mutation methods.

**Boundary regarding `null`:** the example intentionally rejects `null` because `null` does not satisfy `instanceof String`; `List.copyOf` also disallows `null` elements. If your application contract permits `null`, write an explicit policy (and do not use `List.copyOf` for lists containing `null`). `List.copyOf` does not deep-copy mutable objects; here `String` is immutable, so it fits well.

**Limitation:** even after copying, if elements are mutable objects, copying the collection does not automatically make those objects immutable. Hence "right type" and "immutable data" are two distinct concerns.

## 6. Checking Types with `Class<T>` When Working with Generic APIs

A reusable method supporting multiple element types can accept a **type token** `Class<T>` and check each element via `Class.cast`. This avoids unchecked casts because `Class.cast` checks each object at runtime against the passed class.

Create `ClassTokenDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ClassTokenDemo {
    static <T> List<T> checkedCopy(
            List<?> source,
            Class<T> elementClass) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(elementClass, "elementClass");

        List<T> result = new ArrayList<>();
        for (Object item : source) {
            result.add(elementClass.cast(item));
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<?> supplied = List.of(10, 20);
        List<Integer> numbers =
                checkedCopy(supplied, Integer.class);
        System.out.println(numbers);

        try {
            checkedCopy(List.of("10", 20), Integer.class);
        } catch (ClassCastException ex) {
            System.out.println("rejected mixed types");
        }
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:unchecked -Xlint:rawtypes ClassTokenDemo.java
java ClassTokenDemo
```

```text
[10, 20]
rejected mixed types
```

Here:

- `static <T> List<T> checkedCopy(...)` declares a **generic method type parameter**; calling it with `Integer.class` determines `T` as `Integer`.
- `List<T> result = new ArrayList<>()` uses diamond and preserves type information internally.
- `elementClass.cast(item)` checks whether each object can be treated as `T`; a mismatch throws `ClassCastException` **right at the boundary**, before the bad element enters the result list.
- `List.copyOf` produces an unmodifiable result through collection APIs; the example rejects `null` by contract and is not intended as a replacement for deep copying.

**Limitation of `Class<T>`:** you can obtain `String.class` or `Integer.class`, but there is **no** literal `List<String>.class`. When validating nested generic data like `List<List<String>>` or `Map<String, List<Integer>>`, you must validate **every structural level and every element**, or use a data decoder with an appropriate generic type representation and validate the result. `List.class` checks only the container level.

## 7. Diamond and Type Inference: When *No Warning* Still Requires Care

Not every type problem produces an unchecked warning. For instance, Java 10+ has `var`:

```java
List<String> first = new ArrayList<>();
var second = new ArrayList<String>();
var broad = new ArrayList<>();
```

This is **illustrative code**, assuming `List`/`ArrayList` imports inside a method. On the first line, target type `List<String>` lets diamond infer `String`. The second line uses `var`, but the constructor already specifies `String`, so the variable type is inferred as `ArrayList<String>`. The third line lacks a sufficiently concrete element constraint, so in this situation it infers `ArrayList<Object>` — **no unchecked warning**, yet broader than intended if the application expects only strings.

Create `DiamondInferenceDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class DiamondInferenceDemo {
    public static void main(String[] args) {
        List<String> typed = new ArrayList<>();
        typed.add("one");

        var broad = new ArrayList<>();
        broad.add("two");
        broad.add(3);

        System.out.println(typed);
        System.out.println(broad);
        System.out.println(
            broad.get(1).getClass().getSimpleName()
        );
    }
}
```

```bash
javac -encoding UTF-8 -Xlint:unchecked -Xlint:rawtypes DiamondInferenceDemo.java
java DiamondInferenceDemo
```

```text
[one]
[two, 3]
Integer
```

The bug here, if any, lies in **type design intent**: wanting `List<String>` while writing a declaration that leads the compiler to pick `Object`. The compiler **accurately checked the `ArrayList<Object>` contract that the code actually requested**, so it has no reason to emit an unchecked warning.

**Clearer style for modern applications:** `List<String> values = new ArrayList<>();` to expose the interface; or `var values = new ArrayList<String>();` when `var` is genuinely desired. Do not expect Java to change `broad`'s type after seeing `add("two")`.

## 8. Distinguishing Common Unchecked Warning Categories

### 8.1. Unchecked call

For example, `List raw = ...; raw.add(value);`. The compiler has no concrete type `E` to verify the argument to `add(E)`. **Root fix:** remove the raw declaration and declare the proper type argument; if data is truly unknown, use `List<?>` and do not add arbitrarily.

### 8.2. Unchecked conversion

For example, `List<String> values = raw;`. The compiler cannot prove every element in the raw collection is `String`. **Root fix:** receive as `List<?>` then validate and copy, or improve the source API to return `List<String>` with an actually enforced contract.

### 8.3. Unchecked cast

Suppose `Object unknown` is expected to be a list:

```java
if (unknown instanceof List<?> values) {
    // Now each element of values can be checked.
}
// Avoid: List<String> names = (List<String>) unknown;
```

This is an **illustrative snippet**, without declaring `unknown`. Checking `instanceof List<?>` only confirms the container is a `List`; it **does not verify** that every element is `String`. Use the workflow in Section 5 or 6 to convert it into a typed list.

### 8.4. Generic varargs and heap pollution

Another unchecked warning can appear when using **varargs of a non-reifiable generic type**, such as a method taking `List<String>...`. Varargs are implemented via arrays; if the array or an alias is used unsafely, wrongly typed data can enter and fail only when read.

**Heap pollution** is the state where a variable of a parameterized type refers to an object incompatible with that type (commonly from raw/unchecked operations or generic arrays/varargs). Do not resolve it by adding arbitrary casts.

`@SafeVarargs` can be placed on eligible methods or constructors **only after verifying that the implementation truly does nothing unsafe with the varargs array**. This annotation is a **pledge by the API author**, not an automatic verification. If you cannot prove safety, switch to `List<List<T>>` or another easily verifiable generic input structure; avoid suppressing warnings on the entire class.

## 9. When Is `@SuppressWarnings("unchecked")` Acceptable?

Sometimes code integrating with legacy APIs, reflection, or complex generic infrastructure requires a cast where the program knows an **invariant** that cannot be fully expressed to the compiler. Suppression may then be needed, provided it satisfies:

1. **Smallest possible scope:** place it on the specific local variable or method involved, never silencing warnings for an entire package/class unnecessarily.
2. **A sound safety argument:** prove from source contracts/data flow that elements match the desired type argument; do not rely solely on "it passed in my local tests".
3. **Validate at boundaries when possible:** if data comes from outside, check individual elements or pass through typed APIs first.
4. **Do not hide other warnings:** keep `-Xlint:unchecked` enabled in CI where feasible and review suppression sites periodically.
5. **Do not equate suppression with fixing:** the annotation **only changes compiler diagnostics**; it inserts no runtime checks and does not prevent heap pollution.

**Prefer avoiding suppression:** `ValidatedCopyDemo` and `ClassTokenDemo` produce typed results via real checks. If suppression must remain at a conversion point, code review should state clearly **which invariant** guarantees the conversion is safe.

## 10. Notes on Problems Diamond Does Not Automatically Solve

| Misconception | Accurate understanding |
| --- | --- |
| "Using `<>` removes all warnings." | Diamond only infers constructor type arguments; it does not fix untrusted data or unchecked casts. |
| "`new ArrayList()` and `new ArrayList<>()` are the same." | The former is a raw constructor; the latter is diamond with generic inference. |
| "An unchecked warning guarantees a runtime exception." | A warning only states the compiler cannot prove safety; failure may occur later or not at all. |
| "No warnings means the business type contract is right." | `var xs = new ArrayList<>()` may validly infer `Object`, which is broader than needed. |
| "Casting `(List<String>)` checks all strings." | Erasure prevents runtime verification of the type argument from that cast alone. |
| "`instanceof List<?>` proves data contains only Strings." | It only proves the container is a `List`, not the element type. |
| "`Class<List<String>>` can be obtained via `List<String>.class`." | Class literals do not exist for parameterized types; verify levels via other mechanisms. |
| "`@SuppressWarnings` makes code type-safe." | It only hides diagnostics; you still need proven contracts or real validation. |
| "`List.copyOf` handles all wrongly typed data." | It creates an unmodifiable collection and rejects `null`, but **does not enforce** arbitrary type arguments. |
| "Checking only the first element is enough." | For lists with dynamic data, **every** element must be checked against the contract. |

### 10.1. Special boundaries

**APIs returning `Object` or raw `Map`:** do not assume it is `Map<String, Integer>`. Check that the object is `Map<?,?>` first, then validate each entry—whether the key is `String` and the value is `Integer`—before copying into `Map<String, Integer>`. For nested structures, do the same at each level.

**Reflection and deserialization:** can construct objects unknown to compile-time generic contracts. Validate data shape against schemas, element types, and business constraints before passing into the typed core. A cast is no substitute for parsing/validation.

**Concurrent mutation:** even right after checking a list, another thread could modify it before copying if shared data allows concurrent mutation. At concurrency boundaries, ensure data ownership, consistent snapshots, or contract-mandated synchronization; iterating over a concurrently modified collection is not an atomic verification.

**External library warnings:** when warnings appear in code you compile, fix call sites or upgrade to supported typed APIs. If they originate inside uncontrolled library code, verify the API and type constraints where data enters; do not write casts just to silence warnings.

## 11. Practical Workflow for Code Review

Suppose you see the warning: "unchecked conversion: required `List<String>`, found `List`". Answer:

1. **Where does the data come from?** Which code created the list? Can `List raw` be changed to `List<String>` right there?
2. **Who adds elements?** Could the list contain `Integer`, `null`, or arbitrary types? Does a raw alias retain write access after casting?
3. **Can the type remain unknown?** If you only iterate or count, use `List<?>` instead of pretending it is a list of strings.
4. **If downstream requires strings:** validate every element with `instanceof String` or `String.class.cast`, copy into `List<String>`, and return that result. Choose an explicit error policy.
5. **Run lint and tests:** compile with `-Xlint:unchecked -Xlint:rawtypes`, test normal data, mixed data, `null`, empty lists, and mutable inputs.
6. **Ensure errors are stopped near the source:** do not let a wrongly typed element travel across layers only to throw `ClassCastException` in reading code.

If a conversion strategy must keep the original list rather than copying, you must prove who owns and can mutate the data, because anyone holding a raw alias can keep adding wrongly typed elements. **Validated copies** are a simple way to isolate untrusted boundaries in many cases.

## 12. Practice Exercises

**Exercise 1 — Finding warnings:** compile `UncheckedDemo` with `-Xlint:unchecked -Xlint:rawtypes`. Classify the flagged lines into rawtypes, unchecked calls, and unchecked conversions. Explain why the exception occurs only when reading the second element.

**Exercise 2 — Fixing at the source:** change the raw collection in `UncheckedDemo` to `List<String>` and `new ArrayList<>()`. Try adding `42`; confirm the error is caught **at compile time**. Remove the number insertion, remove the unchecked conversion and exception catch; re-run so the program is properly typed from the start.

**Exercise 3 — Validating untrusted data:** run `ValidatedCopyDemo` with `List.of("a", "b")`, data containing `Integer`, an empty list, and a `null` argument. Describe the execution path and which inputs are rejected. Add the element index to the error message.

**Exercise 4 — Generic method:** use `checkedCopy(List<?>, Class<T>)` to build `List<Integer>` from an untyped list. Try passing a `String` element to observe rejection near the source; explain why `Class<List<String>>` cannot be created directly.

**Exercise 5 — Diamond + `var`:** run `DiamondInferenceDemo`. Change `var broad = new ArrayList<>()` to `var broad = new ArrayList<String>()`; try adding `3` and verify the compiler blocks the invalid operation even without unchecked warnings.

**Exercise 6 — Code review:** an API receives an `Object` containing `Map<?,?>`, expecting `Map<String, Integer>`. Write a function that validates every entry and copies into `Map<String, Integer>` using diamond. Do not use unchecked casts or class-wide warning suppression.

## 13. Key Takeaways

- **Reading warnings means finding gaps in type evidence**: distinguish rawtypes, unchecked calls/conversions/casts, and runtime failures.
- **Diamond `<>` (Java 7+)** preserves generic inference at constructors when context is clear; it is completely different from raw constructors without angle brackets.
- **Prefer fixing at the source**: declare `List<String>`/`Map<K,V>` explicitly and use `new ArrayList<>()`/`new HashMap<>()`, maintaining type safety from the start.
- **When types are unknown, state that truth** using `List<?>`, then validate every element before putting data into a typed collection.
- **Erasure is why generic casts can be unchecked**; `instanceof List<?>` and `Class<T>` only verify the semantics they actually represent.
- **Do not use `@SuppressWarnings("unchecked")` as a bug fix**. If forced to use it, minimize scope and document the invariant proving safety.
- **Even without warnings, review your type design**: `var` combined with diamond lacking a target type can infer `Object`.
- **New code on modern JDKs** can use `List.of`, `List.copyOf`, pattern matching `instanceof`, and `var` appropriately while continuing to benefit from Java 7's generics/diamond.
