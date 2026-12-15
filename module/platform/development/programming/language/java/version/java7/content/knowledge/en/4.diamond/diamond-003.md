# Distinguishing Diamond (`<>`) from Raw Types in Java

## Learning Objectives

**Diamond** is the `<>` pair in a generic object creation expression, such as `new ArrayList<>()`. It allows the **compiler to infer type arguments** without repeating `String`, `Integer`, or long generic types after `new`. This syntax was added in **Java 7** and remains widely used in modern Java.

**Raw type** is the use of a generic type's name **without type arguments**, such as `List` instead of `List<String>`, or `new ArrayList()` instead of `new ArrayList<>()`. Java still allows raw types for compatibility with legacy code and APIs, but the current JLS **strongly discourages using raw types in new code** because they weaken compile-time type checking.

After this lesson, you should be able to:

- Accurately identify parameterized generics, diamond syntax, and raw types.
- Explain why `new ArrayList<>()` is not equivalent to `new ArrayList()` even though both create an `ArrayList`.
- Understand how the compiler infers types from context and the limits of inference.
- Understand `rawtypes`, `unchecked`, **heap pollution**, and why `ClassCastException` can occur when reading from a list.
- Choose safe declarations and conversions in Java 17+ code; use `List<?>` when the element type is unknown instead of misusing raw types.

**Version context:** Generics were introduced in Java 5; diamond was added in Java 7. The type safety, raw type, and type inference principles below still apply in modern Java. The examples compile with Java 17; whenever syntax from versions after Java 7 is used, the lesson notes it explicitly.

## 1. Look at the Angle Brackets to Tell Them Apart

With the same goal of creating a list of strings, the ways of writing below are **not equivalent in type safety**:

~~~java
List<String> a = new ArrayList<String>(); // Generic, explicit types on both sides
List<String> b = new ArrayList<>();       // Generic + diamond, compiler infers String
List<String> c = new ArrayList();         // Raw constructor, unchecked conversion
List d = new ArrayList();                 // Raw on both sides
List e = new ArrayList<>();               // Left-hand side is still raw, not type-safe
~~~

These are **illustrative lines**, placed inside a class/method that imports `java.util.List` and `java.util.ArrayList`. Examples `c`, `d`, and `e` are provided **for recognition and fixing**, not as a style to adopt.

| Declaration | Does compiler know target element type? | Has raw type? | Consequence |
| --- | --- | --- | --- |
| `List<String> x = new ArrayList<String>();` | Yes, `String` | No | Type-safe, though type argument is repeated |
| `List<String> x = new ArrayList<>();` | Yes, `String` | No | Concise style, generally recommended |
| `List<String> x = new ArrayList();` | Variable `x` has type `String`, but conversion from raw is **unchecked** | Yes, in object creation expression | Compiler cannot prove conversion safety |
| `List x = new ArrayList();` | No, accessing via `x` loses element type info | Yes | Easy to mix element types; warns on unsafe operations |
| `List x = new ArrayList<>();` | **No**: variable `x` is still raw `List` | Yes, in target variable type | Diamond on `new` cannot fix a raw declaration |

**Quick reading rule:** `<String>` is a **concrete type argument**; `<>` is a **request to infer type arguments at object creation**; omitting `<...>` altogether where a generic is expected can produce a **raw type**.

Distinguish `List` from **non-generic types** like `String`: `String` has no `<T>`, so the name `String` itself is **not** a raw type. Also, diamond must be attached to an **instantiable generic class**; you cannot write `new List<>()` because `List` is an interface.

## 2. How Does Diamond Work at Compile Time?

### 2.1. The compiler infers types rather than "leaving them blank"

Example:

~~~java
Map<String, List<Integer>> scores = new HashMap<>();
~~~

On the left, the expected type is `Map<String, List<Integer>>`. For the expression `new HashMap<>()`, the compiler can infer the type arguments of class `HashMap<K,V>` as `String` and `List<Integer>`. In terms of type checking, that is equivalent to the full form:

~~~java
Map<String, List<Integer>> scores =
        new HashMap<String, List<Integer>>();
~~~

If you omit diamond:

~~~java
Map<String, List<Integer>> scores = new HashMap();
~~~

then `HashMap()` is a **raw type instantiation**; assigning it to a parameterized type requires an `unchecked conversion`, and the compiler must issue a warning. **The type on the left-hand side does not turn a raw constructor into a generic constructor.**

JLS §15.9 specifies that `<>` causes **the class's type arguments to be inferred**. The compiler relies on the initialization expression, constructor arguments, and expected context, not on arbitrary data added to the list later.

### 2.2. Common inference contexts

~~~java
List<String> names = new ArrayList<>();     // Target type of assignment
List<Integer> emptyNumbers = new ArrayList<>();

// In a method call with a List<String> parameter:
// useNames(new ArrayList<>());

// In a method declared to return List<String>:
// return new ArrayList<>();
~~~

The two commented lines with `useNames` and `return` **illustrate context**, not standalone statements. The compiler can use the parameter type or expected return type to solve the inference problem. Do not assume the compiler looks at subsequent `add(...)` statements to "revise" an already inferred generic type.

### 2.3. When there is no sufficiently specific target type

In Java 10+, `var` infers the **local variable's** type from the initializer expression. Be careful with:

~~~java
var values = new ArrayList<>(); // Infers ArrayList<Object>
values.add("text");            // Valid
values.add(123);               // Also valid
~~~

This snippet uses **Java 10+**, not Java 7 syntax. Because there is no `List<String>` on the left and the constructor provides no specific type constraint, the inferred result is `ArrayList<Object>`. The code **does not become a raw type**, yet it **does not guarantee strings only**.

If the goal is a list containing only strings, write explicitly:

~~~java
List<String> values = new ArrayList<>();
// or, with Java 10+:
var values2 = new ArrayList<String>();
~~~

Key point to remember: **diamond can infer `Object` when constraints are missing**. Therefore, "having `<>`" does not mean the compiler inferred the exact domain type the programmer intended.

## 3. Safe Program: Generics Combined with Diamond

Save as `DiamondSafetyDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class DiamondSafetyDemo {
    static int count(List<String> names) {
        return names.size();
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        names.add("Mai");

        Map<String, List<Integer>> scores = new HashMap<>();
        scores.put("team", new ArrayList<>(List.of(10, 20)));

        System.out.println("first=" + names.get(0));
        System.out.println("count=" + count(new ArrayList<>(names)));
        int sum = scores.get("team").stream()
                .mapToInt(Integer::intValue).sum();
        System.out.println("sum=" + sum);
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac --release 17 DiamondSafetyDemo.java
java DiamondSafetyDemo
~~~

Stdout:

~~~text
first=Lan
count=2
sum=30
~~~

Explanation:

1. `new ArrayList<>()` for `names` infers `String` from `List<String>`. A call `names.add(123)` (if added) is rejected **at compile time**.
2. `new HashMap<>()` infers two type arguments, even though the value is a nested generic `List<Integer>`.
3. `new ArrayList<>(List.of(10, 20))` creates a list of `Integer`. `List.of` is an API introduced in Java 9 and **is used here because the example targets Java 17+**; it is not part of the original diamond feature.
4. `count(new ArrayList<>(names))` demonstrates a generic `new` expression inferred when passed as an argument to a method expecting `List<String>`.
5. `Integer::intValue` with `sum()` computes 30. This example uses current APIs and syntax; the core focus of the lesson is **type safety and `<>` syntax**, not the Stream API.

Unlike raw types, for `names` the compiler knows `get(0)` returns `String`, so no manual cast is required at the use site.

## 4. What Guarantees Do Raw Types Lose?

### 4.1. Raw types remain syntactically valid, but are not for new code

Example:

~~~java
List raw = new ArrayList();
raw.add("Lan");
raw.add(123);
~~~

This is **code for recognizing errors**, not a design recommendation. Here `List` and `ArrayList` are raw, so the compiler cannot guarantee that all elements obey a type argument like `String`. Calling `raw.add(...)` invokes an erased generic method and triggers an **unchecked warning**; if `-Xlint:rawtypes` is enabled, the raw `List`/`ArrayList` types also produce warnings.

Raw types exist so source code can interoperate with legacy APIs; the current Java specification still describes them but **strongly recommends avoiding raw types in new code**. Do not suppress warnings wholesale just to keep writing raw types.

### 4.2. `unchecked` differs from a compile error

Two examples:

~~~java
List<String> good = new ArrayList<>(); // No unchecked conversion needed
List<String> risky = new ArrayList();  // Compiles, but with unchecked warning
~~~

On the second line, the compiler cannot prove that the object obtained from the raw type actually conforms to `List<String>`. For compatibility, the language permits the conversion **with a warning**. A warning is not a certificate of safety; it warns that the static type system cannot fully verify the risk.

Conversely, properly typed generic code is blocked immediately when adding a wrongly typed element:

~~~java
List<String> names = new ArrayList<>();
names.add(42); // COMPILE ERROR: int/Integer cannot be used as String
~~~

This is an **intentionally non-compiling example**. Fix it by adding only `String`, or deliberately changing the data model; do not delete type arguments just to "get past the compiler".

### 4.3. Heap pollution and delayed `ClassCastException`

*Heap pollution* occurs when a variable of a parameterized type (such as `List<String>`) actually refers to an object containing elements that do not match that type. It can arise from raw types, unchecked conversions, or certain other unsafe operations. A dangerous bug is that code **writing wrongly typed data does not fail immediately**, whereas code **reading under the declared type** throws an exception later.

Complete program `RawTypePitfallDemo.java` (to observe the harm of raw types):

~~~java
import java.util.ArrayList;
import java.util.List;

public class RawTypePitfallDemo {
    public static void main(String[] args) {
        List raw = new ArrayList();
        raw.add("Lan");
        raw.add(123);

        List<String> names = raw; // Unchecked conversion
        System.out.println("size=" + names.size());

        try {
            for (String name : names) {
                System.out.println(name.toUpperCase());
            }
        } catch (ClassCastException ex) {
            System.out.println("ClassCastException");
        }
    }
}
~~~

Run to observe compile-time warnings and runtime consequences:

~~~bash
javac --release 17 -Xlint:rawtypes,unchecked RawTypePitfallDemo.java
java RawTypePitfallDemo
~~~

Stdout of the **`java` command**:

~~~text
size=2
LAN
ClassCastException
~~~

The `javac` command emits `rawtypes` and `unchecked` warnings at the relevant lines; exact wording and warning counts may vary across compilers, so compiler diagnostics are not placed in a fixed stdout block.

**Mechanism:** `raw.add(123)` lets an `Integer` slip into the list. `List<String> names = raw` performs an unchecked conversion. When the loop `for (String name : names)` retrieves the second element, the compiler has inserted a check/cast for `String`; the actual value is `Integer`, causing `ClassCastException`. Having `size()` return 2 does not prove both elements are `String`.

This is why the compiler asks you to inspect warnings: the source of corrupted data can be in one place, while the exception appears far away.

## 5. Diamond Does Not Replace the Variable's Generic Type

A common mistake is thinking that adding `<>` on the right-hand side is enough to eliminate rawness:

~~~java
List words = new ArrayList<>();
words.add("one");
words.add(2);                   // Call through raw variable: unchecked warning
~~~

**The variable `words` still has the raw type `List`**, because the left-hand side omits `<String>`. The compiler cannot use diamond on the right to turn a raw declaration into `List<String>`.

Correct fix:

~~~java
List<String> words = new ArrayList<>();
words.add("one");
// words.add(2);                // Will be rejected by the compiler
~~~

Conversely, do not drop diamond and hope the left-hand side alone keeps things safe:

~~~java
List<String> words = new ArrayList(); // Unchecked warning
~~~

**Always check both sides**: variable/parameter/return types should express the appropriate generic type, and the instantiation expression should use diamond or explicit type arguments.

### 5.1. Do not confuse with `List<Object>` and `List<?>`

| Type | Meaning | Can add `String` via this variable? | Retrieved as what type? |
| --- | --- | --- | --- |
| `List<String>` | Elements checked as `String` | Yes | `String` |
| `List<Object>` | List containing `Object` values | Yes | `Object` |
| `List<?>` | List with **unknown** element type | No, except `null` | `Object` |
| Raw `List` | Skips type parameter checks on many operations | Possible, usually with unchecked warning | `Object` |

Key points:

- `List<?>` is a **parameterized type with a wildcard**, **not a raw type**. It is the safe choice for **reading/iterating** a list whose element type is unknown.
- `List<Object>` and `List<String>` are not freely interchangeable: Java generics are generally **invariant**. You cannot treat a `List<String>` as a `List<Object>` and then insert an `Integer`.
- `List<?>` restricts adding elements not due to a missing feature, but because the compiler **does not know which specific type** is allowed; that prevents many dangerous type errors.
- Using `Object` or `?` must match the API's actual contract. If it is really `List<String>`, write `List<String>`; do not use wildcards just to avoid declaring types.

## 6. How to Safely Replace Raw Types When Receiving Untrusted Element Types

If your own API can be changed, **put the generic type in the signature**:

~~~java
// Prefer designing with a concrete type if business logic guarantees elements are String:
static List<String> loadNames() {
    return new ArrayList<>();
}
~~~

This is an **illustrative method placed inside a class** that imports `List` and `ArrayList`.

When you must accept a list with **no element type contract**, declare that uncertainty openly with `List<?>` and validate each element before producing a typed copy.

Create `ValidatedCopyDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.List;

public class ValidatedCopyDemo {
    static List<String> checkedStrings(List<?> source) {
        List<String> result = new ArrayList<>();
        for (Object element : source) {
            if (!(element instanceof String text)) {
                throw new IllegalArgumentException("Expected String");
            }
            result.add(text);
        }
        return result;
    }

    public static void main(String[] args) {
        List<?> ok = List.of("java", "diamond");
        System.out.println(checkedStrings(ok));

        List<?> mixed = List.of("java", 7);
        try {
            System.out.println(checkedStrings(mixed));
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 ValidatedCopyDemo.java
java ValidatedCopyDemo
~~~

Stdout:

~~~text
[java, diamond]
Expected String
~~~

Explanation:

1. `List<?>` is a compiler-checked type; the loop reads each element as `Object` without silently assuming `String`.
2. `instanceof String text` checks the type and binds `text` as a `String` variable when valid. This is **pattern matching for `instanceof`**, stable since **Java 16** and usable in Java 17+.
3. Only validated elements are added to `List<String> result = new ArrayList<>()`. Diamond preserves type safety here.
4. Mixed data is caught at the **validation boundary** with an intentional `IllegalArgumentException`, rather than causing a hard-to-trace `ClassCastException` at a later read site.
5. `List.of` is a Java 9+ API; it is used to construct concise inputs for a Java 17+ example and is not presented as Java 7 syntax.

With a raw API from a third party, you can receive the result into `List<?>` and validate data as shown above. Do not immediately cast to `List<String>` and add `@SuppressWarnings("unchecked")`: the annotation only **hides the warning**, it does not check element contents. Incompletely checked casts should only live inside a controlled adapter layer backed by type-invariant evidence and corresponding tests.

**Important limitation:** Creating `new ArrayList<>(rawCollection)` or casting `(List<String>) rawList` does not automatically verify that elements are all `String`. If the source may hold multiple types, you must check each element or update the source API to expose the proper type.

## 7. Diamond and Type Erasure: Why Does Runtime Look the Same?

Java's generic types are checked primarily at **compile time**, and much of the type argument information is removed from runtime types (*type erasure*). Therefore:

~~~java
List<String> a = new ArrayList<>();
List<Integer> b = new ArrayList<>();
System.out.println(a.getClass() == b.getClass()); // true
~~~

This is an **illustrative snippet** inside a method that imports `List` and `ArrayList`. Both objects are `ArrayList` instances at runtime. This **does not make diamond equivalent to raw types**: the compiler already checked `a.add(...)` against `String` and `b.add(...)` against `Integer` before execution.

Because of erasure, you cannot check the element type of an entire list using `instanceof List<String>`. To verify data without a type contract, validate individual elements or use an appropriate schema/decoder. Compile-time generic safety and runtime input validation solve **two different layers of problems**, and both are necessary.

## 8. Common Errors and Misconceptions

1. **"Omitting type arguments is also a form of inference":** false. `new ArrayList()` is raw; `new ArrayList<>()` triggers diamond inference.
2. **"Having `List<String>` on the left makes a raw constructor safe":** false. `List<String> x = new ArrayList();` still involves an unchecked conversion.
3. **"Just add diamond on the right-hand side":** false. `List x = new ArrayList<>();` still has a raw variable on the left-hand side.
4. **"Diamond always infers the type I want":** false. Without sufficient constraints—such as `var x = new ArrayList<>()` in Java 10+—the element type may be `Object`.
5. **"The compiler warns, but if the app runs, it's fine":** there is no such guarantee. Raw/unchecked code can cause heap pollution and throw `ClassCastException` at read time.
6. **"Generics are just syntax, because at runtime everything is ArrayList":** false. Compile-time type checking is a major safeguard that blocks bugs before execution.
7. **"`List<?>` is raw":** false. A wildcard is a valid type argument and blocks unsafe write operations.
8. **"`List<Object>` accepts `List<String>`":** false in normal generics because of invariance.
9. **"`@SuppressWarnings` fixes mixed data":** false. It only controls compiler diagnostics; you need API constraints, validated adapters, and tests.
10. **"You can write `new List<>()`":** false because `List` is an interface. Instantiate a concrete class like `new ArrayList<>()`.
11. **"Diamond applies to every pair of generic angle brackets":** false. Diamond is syntax **inside a generic instance creation expression**; do not write `List<> names` in a variable declaration.
12. **"Every diamond variant came from Java 7":** false. For example, diamond support with anonymous classes was expanded in Java 9; when code must remain Java 7–compatible, verify the target language level. For Java 17+ projects, standard generic instantiation as shown here is stable.

## 9. Checklist When Reading or Fixing Code

Whenever you see `List`, `Map`, `Set`, `Optional`, `Comparable`, or a custom generic class:

1. **Check variable, parameter, and return declarations:** can explicit type arguments like `List<String>` or `Map<String, Integer>` be used?
2. **Check `new` expressions:** does it use `<>` or explicit type arguments, or is it creating a raw type?
3. **Check compiler output:** enable `javac -Xlint:rawtypes,unchecked` (or the equivalent build warning flags) to find where type checking is lost.
4. **Check data sources:** if a source returns raw or mixed data, is there an element-by-element validated copy before inserting into a typed collection?
5. **Distinguish unknown from Object:** data of unknown type should generally go through `List<?>`; only consider `List<Object>` when a list is intentionally designed to hold heterogeneous objects.
6. **Maintain version compatibility:** examples with `var`, `List.of`, and `instanceof String s` require Java 10, 9, and 16 respectively; basic diamond has existed since Java 7.

## 10. Self-Test

**Question 1.** Does `List<String> a = new ArrayList();` produce a compile error?  
**Answer:** Normally it **still compiles**, but with an `unchecked conversion` warning. Use `new ArrayList<>()` to preserve type safety.

**Question 2.** In `List b = new ArrayList<>();`, does variable `b` have type `List<String>`?  
**Answer:** **No.** `b` is a raw `List`, because the left-hand side has no type arguments. Diamond on the right does not restore type information to the variable.

**Question 3.** Does `var c = new ArrayList<>();` in Java 17 default to `ArrayList<String>`?  
**Answer:** **No.** With no specific constraints, the compiler infers `ArrayList<Object>`.

**Question 4.** Does `List<String> a = new ArrayList<>(); a.add(5);` run and then throw `ClassCastException`?  
**Answer:** **No.** That is a **compile-time** error; `add` requires `String`.

**Question 5.** Why can reading an element in the raw-type example fail even though `size()` returns normally?  
**Answer:** Checking list size does not inspect individual element types. Only when the program tries to retrieve an `Integer` as a `String` does the runtime cast fail.

**Question 6.** If you receive a `List` from an API without verified element types, should you cast directly to `(List<String>)` or iterate over `List<?>` to validate?  
**Answer:** Prefer accepting it as `List<?>`, validating each element, and creating a new `List<String>`. Only perform an unchecked cast if a guaranteed, controlled type invariant truly exists.

## Official References

- [Oracle Java SE 7 — Java Programming Language Enhancements](https://docs.oracle.com/javase/7/docs/technotes/guides/language/enhancements.html): origin of diamond in Java 7, used to confirm the release milestone.
- [JLS Java SE 25 §15.9 — Class Instance Creation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.9): current specification for `new GenericClass<>()` and type argument inference.
- [JLS Java SE 25 §4.5 — Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): type arguments, wildcards, and generic type rules.
- [JLS Java SE 25 §4.8 — Raw Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.8): definition of raw types, warnings, and legacy compatibility reasons.
- [JLS Java SE 25 §5.1.9 — Unchecked Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.9): why converting from raw to generic produces warnings.
- [JLS Java SE 25 §4.12.2 — Variables of Reference Type](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.12.2): risk of heap pollution when a parameterized variable receives data violating its contract.
- [Oracle — Type Inference for Generic Instance Creation](https://docs.oracle.com/javase/8/docs/technotes/guides/language/type-inference-generic-instance-creation.html): canonical example of `new HashMap<>()` versus raw `new HashMap()`; used as **syntax explanation evidence**, while the current JLS is authoritative for semantics.
- [Oracle — Java Tutorials, Raw Types](https://docs.oracle.com/javase/tutorial/java/generics/rawTypes.html): examples of interacting with raw types and unchecked conversions, used to understand raw type pitfalls rather than as a new design pattern.

**Takeaway:** `<>` **asks the compiler to infer types at object creation**; **omitting type arguments completely** creates a raw type at that generic site. Keep concrete types in APIs and variables, use diamond with `new`, handle unknown data using wildcards and deliberate validation, so type errors are caught early.
