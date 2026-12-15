# Context-Based Type Parameter Inference with Diamond (`<>`) and When to Write Explicit Types

## 1. Objectives

In Java, a generic declaration can contain multiple type parameters:

~~~java
Map<String, List<Integer>> groups = new HashMap<String, List<Integer>>();
~~~

When the left-hand side already fully specifies the type, repeating `<String, List<Integer>>` at instantiation makes code longer without adding information. Since **Java 7**, the **diamond operator** `<>` lets the compiler infer the type parameters of the **generic class being instantiated**:

~~~java
Map<String, List<Integer>> groups = new HashMap<>();
~~~

Both expressions convey the same intent of creating a `HashMap<String, List<Integer>>`. Diamond syntax **is still supported and used in modern Java**, without requiring an old JDK 7 installation. This lesson practices on JDK 21 or a newer JDK supporting `--release 21` compilation.

After this lesson, you will:

- Understand the "context" the compiler can use when encountering `new ArrayList<>()`.
- Know how to choose between **declaring the type on the left**, **explicit type arguments on the right**, and **`var`**.
- Recognize cases where missing information causes `<>` to infer `Object` instead of the intended type.
- Distinguish compile-time type inference from runtime data types; avoid raw types and variance mistakes.
- Compile and run a standalone example and verify actual output.

## 2. Mechanism: Where Does the Compiler Get Type Information?

Suppose you have:

~~~java
List<String> names = new ArrayList<>();
~~~

The compiler observes:

1. The **target type (`target type`)** of the variable is `List<String>`.
2. `ArrayList<E>` is a generic class implementing `List<E>`.
3. It constrains parameter `E` so the created object is compatible with the target type and infers `E` as `String`.
4. The code is type-checked at **compile time**. For instance, `names.add("Java")` is valid whereas `names.add(42)` reports a compile error.

This does not mean the runtime maintains two separate classes `ArrayList<String>` and `ArrayList<Integer>`. Java uses **type erasure** for most generic parameter information at runtime. Diamond supports static type checking; `<>` itself does not create a new runtime data type.

### 2.1. Declaration or assignment context

~~~java
List<String> names = new ArrayList<>();
Map<String, Integer> scores = new HashMap<>();

List<String> otherNames;
otherNames = new ArrayList<>();
~~~

In each case, the assignment context provides the target type. You may also place explicit types on the right if desired:

~~~java
List<String> names = new ArrayList<String>();
~~~

Writing both sides in full remains valid; in clear cases like the above, `<>` is usually easier to read.

### 2.2. Argument context in method calls

~~~java
static void consume(List<String> values) {
    System.out.println(values.size());
}

// Inside another method:
consume(new ArrayList<>());
~~~

This is an **illustrative snippet** that must be placed in a class to run. The `List<String>` parameter of `consume` supplies context for `new ArrayList<>()`; the compiler does not default to `ArrayList<Object>` everywhere.

When a call involves overloads, generic bounds, or multiple interdependent parameters, inference must satisfy **all constraints**. If no valid solution can be determined, the compiler reports an error; `<>` has no authority to ignore type constraints.

### 2.3. Return type context

~~~java
static List<String> emptyNames() {
    return new ArrayList<>();
}
~~~

The method is declared to return `List<String>`, so `new ArrayList<>()` in `return` is checked against the corresponding target type. This syntax is valid on modern JDKs and compiles at Java 21 level.

### 2.4. Data passed to the constructor can also constrain the type

~~~java
var copy = new ArrayList<>(List.of("A", "B"));
~~~

Here there is no `List<String>` declaration on the left, yet `List.of("A", "B")` supplies `String` values; the compiler infers the element type, so `copy` has type `ArrayList<String>`.

Both companion features are modern additions: `List.of(...)` arrived in Java 9 and local variable inference with `var` arrived in Java 10. **Diamond came from Java 7**; do not confuse the release history of each feature. Examples throughout this lesson intentionally use JDK 21 to show idioms applicable today.

## 3. When Context Is Missing: `var` + `<>` Does Not Know What You Will Add Later

Look at two declarations:

~~~java
List<String> names = new ArrayList<>();
var values = new ArrayList<>();
~~~

On the first line, the compiler knows the target is `List<String>`. On the second line, `var` asks to infer the variable's type **from the initializer expression**, and `new ArrayList<>()` has no arguments constraining `E`. The inferred type is `ArrayList<Object>`.

~~~java
var values = new ArrayList<>();
values.add("text");     // Valid
values.add(21);         // Also valid: element type is Object
~~~

Adding a string first **does not make** the compiler go back and revise `values` to `ArrayList<String>`. The variable's type is determined at its declaration.

If you need a list of strings, choose **one** of these two options:

~~~java
List<String> values = new ArrayList<>(); // Clear target type on the left
var values2 = new ArrayList<String>();   // Clear generic type on the right
~~~

Both enforce storing `String` under normal type checking. With `var`, you can also preserve a concrete type by supplying clear data in the constructor, such as `var copy = new ArrayList<>(List.of("A", "B"))`.

The same situation applies to an empty map:

~~~java
var cache = new HashMap<>();                // HashMap<Object, Object>
var typedCache = new HashMap<String, Long>(); // HashMap<String, Long>
Map<String, Long> another = new HashMap<>(); // HashMap<String, Long> at instantiation
~~~

The `var` syntax is valid for **local variables with an initializer expression**; do not use `var` to infer fields, method parameters, or return types of ordinary methods.

**Core lesson:** `<>` means **"infer generic parameters from the facts available right here"**, not **"infer from values added later"**.

## 4. Complete Java Example: Inference from Multiple Contexts

Create `src/main/java/demo/DiamondContextExample.java` in your example directory:

~~~java
package demo;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class DiamondContextExample {
    private DiamondContextExample() {
    }

    static void acceptStrings(List<String> values) {
        System.out.println("argumentSize=" + values.size());
    }

    static List<String> emptyNames() {
        return new ArrayList<>();
    }

    static void seed(Map<String, List<Integer>> groups) {
        groups.put("backend", new ArrayList<>());
        groups.get("backend").add(7);
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("Java");

        List<Integer> numbers = new ArrayList<>(List.of(7, 21));
        Map<String, List<Integer>> groups = new HashMap<>();
        seed(groups);
        acceptStrings(new ArrayList<>());

        var loose = new ArrayList<>();
        loose.add("text");
        loose.add(21);

        var strict = new ArrayList<String>();
        strict.add("typed");

        var copy = new ArrayList<>(List.of("A", "B"));

        System.out.println("names=" + names);
        System.out.println("numbers=" + numbers);
        System.out.println("backend=" + groups.get("backend"));
        System.out.println("returned=" + emptyNames());
        System.out.println("loose=" + loose);
        System.out.println("strict=" + strict);
        System.out.println("copy=" + copy);
    }
}
~~~

From the directory containing `src/`, compile at Java 21 level and run:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/DiamondContextExample.java
java -cp out demo.DiamondContextExample
~~~

Exact stdout:

~~~text
argumentSize=0
names=[Java]
numbers=[7, 21]
backend=[7]
returned=[]
loose=[text, 21]
strict=[typed]
copy=[A, B]
~~~

### Detailed walkthrough

| Example line | Source of type information | Determined type |
| --- | --- | --- |
| `List<String> names = new ArrayList<>()` | Target type at declaration | `ArrayList<String>` |
| `List<Integer> numbers = new ArrayList<>(List.of(7, 21))` | Target type and constructor argument | `ArrayList<Integer>` |
| `Map<String, List<Integer>> groups = new HashMap<>()` | Two type parameters from left-hand side | `HashMap<String, List<Integer>>` |
| `groups.put("backend", new ArrayList<>())` | Second parameter type of `put` | `ArrayList<Integer>` compatible with `List<Integer>` |
| `acceptStrings(new ArrayList<>())` | Method parameter type | `ArrayList<String>` |
| `return new ArrayList<>()` in `emptyNames` | Method return type | `ArrayList<String>` |
| `var loose = new ArrayList<>()` | No facts constraining element type | `ArrayList<Object>` |
| `var strict = new ArrayList<String>()` | Explicit type on constructor | `ArrayList<String>` |
| `var copy = new ArrayList<>(List.of("A", "B"))` | Constructor argument suffices to determine element type | `ArrayList<String>` |

`groups.get("backend")` is printed separately instead of printing the whole `HashMap` so stdout verification does not depend on map iteration order. The example is self-contained and does not depend on external services, hardcoded paths, time, or unstable data sources.

## 5. When Should You Write Explicit Types?

The goal is not to eliminate every `String`/`Integer` token, but to place type information **where both human readers and the compiler understand the exact intent**.

### 5.1. Initializing an empty container with `var`

If you must use `var` for a local variable and the constructor receives no arguments enabling inference, write the type arguments on the constructor:

~~~java
var users = new ArrayList<String>();
var prices = new HashMap<String, Integer>();
~~~

If you want to write the generic type in only one place, declaring with an explicit target type is also very clear:

~~~java
List<String> users = new ArrayList<>();
Map<String, Integer> prices = new HashMap<>();
~~~

Choose the style that matches your team's conventions; **do not** pick `var x = new ArrayList<>()` merely to save characters when a list needs a specific element type.

### 5.2. Types as part of a method, field, or API contract

~~~java
private final Map<String, List<Integer>> indexes = new HashMap<>();

public List<String> labels() {
    return new ArrayList<>();
}
~~~

This is a **class member snippet for illustration**, not a standalone file. Generic parameters on fields and return types communicate with other parts of the codebase. Diamond only cuts repetition in instantiation expressions; it does not replace publishing the type contract.

### 5.3. The type can be inferred, but is unclear to readers

In a complex constructor expression, writing `new HashMap<String, Integer>(source)` or `Map<String, Integer> copy = new HashMap<>(source)` may express intent more clearly than `var copy = new HashMap<>(source)`, depending on how readable `source` is. Base the decision on **code readability**; the compiler might infer correctly while readers still have to trace backward across multiple places to see the type.

### 5.4. Requiring a different type than the default inferred one

When there is no target type or constructor arguments lack sufficient detail, you must supply type constraints:

~~~java
var ids = new ArrayList<Long>();
var byCategory = new HashMap<String, List<Long>>();
~~~

`<>` cannot read your mind that "later I'll only use `Long`". Making the type explicit also helps the IDE and compiler report errors at the right place when an element has the wrong type.

### 5.5. When generic bounds or overloads make an expression ambiguous

Sometimes multiple generic bounds, overloaded calls, or generic method parameters prevent the compiler from finding a valid inference. Read the error message to pinpoint which constraint failed, then add a target type, explicit generic types, or split complex expressions into clearly typed variables. **Writing explicit types cannot fix a genuinely incompatible assignment.**

## 6. Common Mistakes Even When Using `<>`

### 6.1. Diamond does not replace generics and does not fix raw types

~~~java
List<String> safe = new ArrayList<>(); // Parameterized type + diamond
List raw = new ArrayList();            // Raw type, drops compile-time element checking
~~~

This is an **illustrative snippet**, not a `main` program. With `raw`, the compiler can emit raw/unchecked warnings; code easily admits wrongly typed data and fails when read elsewhere. Do not use raw types to "work around" inference errors. `new ArrayList<>()` uses diamond; `new ArrayList()` does not.

### 6.2. Diamond only instantiates appropriate generic classes

~~~java
List<String> names = new ArrayList<>(); // Valid
// List<String> wrong = new List<>();    // Cannot instantiate interface List
// String wrongText = new String<>();    // String is not a generic class
~~~

The two commented lines intentionally illustrate **non-compiling** code; `<>` does not turn an interface into an instantiable class, nor does it add generic parameters to a non-generic class.

### 6.3. Generics are generally invariant

~~~java
List<Number> numbers = new ArrayList<>(); // Valid, E inferred as Number
// List<Number> bad = new ArrayList<Integer>(); // Invalid
~~~

`Integer` is a `Number`, yet `List<Integer>` is not a subtype of `List<Number>`. If you need a list solely for reading elements as `Number` from various subtypes, consider an appropriate wildcard type in the API, such as `List<? extends Number>`, and understand the restrictions on adding elements. **Diamond does not change generic variance rules.**

### 6.4. Inference does not mean "dynamic typing"

~~~java
List<String> names = new ArrayList<>();
// names.add(42); // Compile error: requires String
~~~

The `List<String>` type remains enforced throughout its entire scope. Even with `var`, the compiler assigns a static type at declaration; `var` is not dynamic typing and does not change its type when receiving later values.

### 6.5. Generic types are not runtime proof

~~~java
List<String> names = new ArrayList<>();
System.out.println(names.getClass().getSimpleName()); // ArrayList
~~~

This is an illustrative snippet; the class object of `ArrayList<String>` does not hold a separate runtime class named `ArrayList<String>`. To validate data from JSON, APIs, or external sources, define an appropriate schema/parser/validation instead of inferring data safety from `<>`.

## 7. Practical Decision Table

| What you are writing | Approach to consider | Reason |
| --- | --- | --- |
| Variable with clear generic type on the left | `List<String> x = new ArrayList<>()` | Reduces repetition and keeps static typing |
| Class field, parameter, or return type | Declare generic parameters in the contract | Callers know the data structure |
| `var` and an empty container | `var x = new ArrayList<String>()` | Avoids `Object` due to missing target type |
| `var` when constructor has clear data | `var x = new ArrayList<>(List.of("A"))` | Compiler infers `String` from the argument |
| Multi-level generics | `Map<String, List<Integer>> x = new HashMap<>()` | Complex target type remains readable |
| Inferred result mismatches requirements | Add target type or explicit class type, check constraints | Pinpoint the real error instead of bypassing warnings |
| Raw types / unchecked casts just to compile | Fix generic declarations/constructors properly | Avoid shifting type errors to runtime |

**Practical rule:** Keep **one clear place** containing meaningful type information in simple instantiation expressions. Avoid both omitting all type information (`var` + `<>` on an empty container) and repeating full types on both sides unnecessarily.

## 8. Self-Practice

**Exercise 1 — Type inference.** Given:

~~~java
List<Long> ids = new ArrayList<>();
var values = new ArrayList<>();
var names = new ArrayList<>(List.of("Linh", "An"));
~~~

What is the actual type argument of `ArrayList` on each line?

**Answer:** `Long`; `Object`; `String`. The first line infers from the target type, the second has no constraining facts, and the third receives constraints from the constructor argument.

**Exercise 2 — Fixing compile errors.** Consider:

~~~java
var queue = new ArrayList<>();
// List<String> names = queue; // Incompatible: ArrayList<Object>
~~~

Fix the declaration of `queue` right away if you want it to hold strings. **Answer:** `var queue = new ArrayList<String>();` or `List<String> queue = new ArrayList<>();`.

**Exercise 3 — Method calls.** Why does `acceptStrings(new ArrayList<>())` compile in the complete example? **Answer:** The argument context supplies parameter `List<String>`; the compiler uses it to constrain the diamond expression.

**Exercise 4 — Generic rules.** Why is `List<Number> x = new ArrayList<Integer>()` invalid even though `Integer extends Number`? **Answer:** `List<Integer>` and `List<Number>` have no subtype relationship; writing `<>` on `List<Number>` infers `Number`.

**Exercise 5 — API design.** Should you choose `var cache = new HashMap<>()` or `Map<String, Long> cache = new HashMap<>()` if the cache must map string codes to `Long` numbers? **Answer:** Choose an explicit target-type declaration or `var cache = new HashMap<String, Long>()`; an empty `var + <>` infers `Object,Object`.

## 9. Checklist and Official References

- [ ] Identify the target type from declaration, assignment, return, or method parameter if available.
- [ ] See clearly which part of the constructor or arguments constrains generic parameters.
- [ ] With `var`, check the type inferred right at the initializer expression; do not rely on subsequent `add`/`put` calls.
- [ ] Do not use raw types or unchecked casts to hide errors.
- [ ] Verify generic limits: invariant type parameters, interfaces/abstract classes cannot be instantiated directly with `new`.
- [ ] Public fields, parameters, and return types express accurate generic contracts.
- [ ] Java 21 examples compile and run cleanly without obsolete tools or APIs.

References: [Java Language Specification `15.9 — Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.9), [JLS `5.2 — Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.2), [Dev.java — Type Inference](https://dev.java/learn/generics/type-inference/). Java introduced diamond in Java 7, though this lesson practices syntax and tooling still suited for currently supported JDKs.
