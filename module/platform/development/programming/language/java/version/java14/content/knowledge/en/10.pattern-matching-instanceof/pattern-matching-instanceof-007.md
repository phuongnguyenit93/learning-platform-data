# Limits on Runtime-Uncheckable Generic Types in instanceof Patterns

**`instanceof` with a type pattern** lets Java both check an object's type and declare a variable of that type, such as `if (value instanceof String text)`. However, when applied to **generics** like `List<String>`, you must distinguish the **static type known to the compiler** from the **type information remaining at runtime**. Java uses *type erasure* for most generic type arguments; therefore, you cannot ask the JVM to directly verify that an arbitrary object is truly a `List<String>` using `instanceof` alone.

In the Java 14 module, pattern matching for `instanceof` was an experimental feature. **Still applicable today:** it became standard in **Java 16** (JEP 394), so the examples below use **Java 17+** without preview flags. An important detail in Java 16+ is that **not every non-reifiable generic type is unconditionally forbidden in `instanceof`**: when the static type of the left-hand expression permits a valid checked *casting conversion* to the target type, some expressions are accepted. This **does not create the ability to verify type arguments at runtime**.

## 1. Why does type erasure limit checking?

The following declarations show distinct **static types**:

~~~java
List<String> names = List.of("An", "Binh");
List<Integer> counts = List.of(1, 2);
~~~

This is an illustrative snippet inside a method where `java.util.List` is imported. The compiler uses the type arguments `String` and `Integer` to constrain calls to `get`, `add`, and other generic methods. At runtime, however, the `List<String>` or `List<Integer>` information of **a specific collection instance** does not become two separate JVM classes. Object type checking focuses on the runtime class/interface, such as `ArrayList` or `List`, rather than inspecting each element and proving it directly via `instanceof`.

For example, `new ArrayList<String>()` and `new ArrayList<Integer>()` both create objects of runtime class `java.util.ArrayList`. The JVM does not have two specialized classes `ArrayList<String>` and `ArrayList<Integer>`.

**Consequence:** `instanceof List<?>` can determine whether a non-null value implements `List`; it **does not prove** that the list contains all `String`s, all `Integer`s, or even any elements at all.

## 2. Reifiable and non-reifiable

A **reifiable** type is a type whose full information is available at runtime according to language rules. Generic types with concrete type arguments are generally **non-reifiable**, whereas generics using only unbounded wildcards are generally **reifiable**.

| Type | Reifiable? | Meaning when used with `instanceof` |
|---|---|---|
| `String` | Yes | The JVM recognizes the concrete class type |
| `List` (raw type) | Yes | Only recognizes `List`; loses generic type safety, so avoid raw types |
| `List<?>` | Yes | Can check whether an object is a `List` and bind a `List<?>` variable |
| `Map<?, ?>` | Yes | Checks whether an object is a `Map` without guaranteeing key/value types |
| `List<String>` | No | Cannot verify `String` separately from the list's runtime class |
| `List<? extends Number>` | No | The `Number` bound is generic information that cannot be directly verified by an instance check from `Object` |
| `List<?>[]` | Yes | Array with a reifiable element type |
| `List<String>[]` | No | Array with a non-reifiable generic element type |

**Do not interpret “non-reifiable” as “can never be written in `instanceof`”.** In Java 16+, compilation also considers the **static type of the left operand** and *casting conversion* legality; the advanced example in section 5 is a valid case. Still, no runtime check automatically inspects each concrete type argument of a list.

### Why is `List<?>` better than raw `List`?

`List<?>` preserves safe generic usage: you can retrieve elements as `Object`, iterate over the list, or read `size()`, while being prevented from arbitrarily adding a `String` or `Integer` because the actual element type is unknown. Raw `List` drops many compiler generic checks and can lead to *unchecked* warnings.

## 3. Valid instanceof patterns from an Object

When receiving a value of static type `Object` (for instance, from an API returning heterogeneous data), the standard pattern is:

~~~java
static String describe(Object input) {
    if (input instanceof List<?> values) {
        return "list(size=" + values.size() + ")";
    }
    return "not-list";
}
~~~

This is an **illustrative method** requiring `import java.util.List;` and placement inside a class.

- Java checks that `input` is non-null and is an object implementing `List`.
- If the pattern matches, the pattern variable `values` has static type `List<?>` and is initialized from `input`.
- If it does not match, the `if` branch does not run.
- No per-element content check is performed.

**Why not write it like this?**

~~~java
// INTENTIONALLY INVALID: does not compile if input has static type Object.
static boolean wrong(Object input) {
    return input instanceof List<String> names;
}
~~~

Here, static type `Object` provides no generic evidence of `String`, and the runtime test cannot confirm a concrete type argument. Therefore, the pattern `List<String> names` is incompatible with an `Object` expression in this case.

For an `Object input`, neither the pattern form `input instanceof List<String> names` nor the type-test form `input instanceof List<String>` is a valid way to demand verification of the `String` type argument.

### An example without a question mark that is still invalid

~~~java
// INTENTIONALLY INVALID: does not compile.
Object input = List.of("a");
if (input instanceof List<Integer> numbers) {
    System.out.println(numbers.size());
}
~~~

The error does not depend on the actual contents of `List.of("a")`: even though the compiler can see the right-hand object creation contains a string, `input` is declared as `Object`, and Java cannot use runtime `instanceof` to prove `List<Integer>`.

## 4. Checking contents when you genuinely need List<String>

If the business requirement is “the input must be a list consisting entirely of strings”, perform a **two-level check**:

1. `input instanceof List<?> list` to verify the collection structure.
2. Iterate through the elements, applying `element instanceof String text` to **each element**.

Then, rather than casting the whole list with an unchecked cast, build a new `List<String>` from the verified strings.

~~~java
static List<String> requireStrings(Object input) {
    if (!(input instanceof List<?> items)) {
        throw new IllegalArgumentException("not a list");
    }

    List<String> result = new ArrayList<>();
    for (Object element : items) {
        if (element instanceof String text) {
            result.add(text);
        } else {
            throw new IllegalArgumentException("non-string element");
        }
    }
    return List.copyOf(result);
}
~~~

This is an **illustrative method** placed inside a class importing `java.util.List` and `java.util.ArrayList`. It requires no unchecked casts. If there is a `null` element, `instanceof String` does not match, so the method rejects it as well. For an empty list, the loop finds no invalid elements and returns an empty string list: a reasonable result when the condition is defined as “every element, if present, is a string”.

**Timing note on validation:** The code above constructs a new list after checking each element. If the source is a mutable collection being modified concurrently, determine proper synchronization or take an appropriate snapshot. A single iteration does not automatically make the source collection immutable or prevent race conditions.

## 5. Java 16+ subtlety: some non-reifiable type patterns are valid

Do not teach the outdated rule that “`instanceof` only allows reifiable types in all cases”. That rule **was relaxed in Java 16**.

Consider:

~~~java
List<Integer> numbers = new ArrayList<>(List.of(10, 20));

if (numbers instanceof ArrayList<Integer> arrayList) {
    System.out.println(arrayList.size());
}
~~~

This snippet is **valid on Java 17+** with `java.util.List` and `java.util.ArrayList` imported.

Why is it accepted?

- The left-hand expression has **static type `List<Integer>`**: the `Integer` part is already established in the input variable's type contract.
- The pattern on the right has type `ArrayList<Integer>`. Java defines a valid *casting conversion* from `List<Integer>` to `ArrayList<Integer>`.
- The runtime check confirms the object is an `ArrayList`; combined with the existing static information, the compiler allows the pattern variable to have type `ArrayList<Integer>`.
- The JVM **does not iterate through the elements to verify they are Integers**. If the program already caused *heap pollution* via raw/unchecked operations, static information may not reflect actual contents and errors can still appear when reading elements.

**Contrasting, invalid case:**

~~~java
// INTENTIONALLY INVALID: List<Integer> does not validly cast
// to ArrayList<String> in this check.
List<Integer> numbers = new ArrayList<>(List.of(10, 20));

if (numbers instanceof ArrayList<String> strings) {
    System.out.println(strings.size());
}
~~~

`Integer` and `String` are incompatible type arguments in this case. Java cannot derive a safe conversion from static type `List<Integer>` to `ArrayList<String>`.

| Expression (Java 17) | Left static type | Compile result | Why |
|---|---|---|---|
| `input instanceof List<?> list` | `Object` | Valid | `List<?>` is reifiable |
| `input instanceof List<String> list` | `Object` | Error | No safe runtime check for type argument `String` |
| `numbers instanceof ArrayList<Integer> a` | `List<Integer>` | Valid | Valid casting conversion from static type |
| `numbers instanceof ArrayList<String> a` | `List<Integer>` | Error | No compatible casting conversion |
| `input instanceof String text` | `Object` | Valid | `String` type is identifiable at runtime |

**Precise takeaway:** Whether the right-hand type is non-reifiable **does not by itself decide** validity in Java 16+; you must consider both the left-hand static type and *casting conversion* rules. Yet compiler acceptance never **implies** that the JVM can verify generic type arguments at runtime.

## 6. Complete, runnable Java 17+ program

Create the file **`GenericInstanceofLimitsDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class GenericInstanceofLimitsDemo {

    static String describe(Object input) {
        if (!(input instanceof List<?> list)) {
            return "not-list";
        }

        int stringCount = 0;
        for (Object element : list) {
            if (element instanceof String text && !text.isBlank()) {
                stringCount++;
            }
        }
        return "list(size=" + list.size()
                + ", nonblankStrings=" + stringCount + ")";
    }

    static List<String> requireStrings(Object input) {
        if (!(input instanceof List<?> items)) {
            throw new IllegalArgumentException("not a list");
        }

        List<String> result = new ArrayList<>();
        for (Object element : items) {
            if (element instanceof String text) {
                result.add(text);
            } else {
                throw new IllegalArgumentException(
                        "non-string element"
                );
            }
        }
        return List.copyOf(result);
    }

    static String refined(List<Integer> numbers) {
        // Valid in Java 17 because the left-hand static type is List<Integer>.
        if (numbers instanceof ArrayList<Integer> arrayList) {
            int sum = 0;
            for (Integer value : arrayList) {
                sum += value;
            }
            return "array-list(sum=" + sum + ")";
        }
        return "not-array-list";
    }

    public static void main(String[] args) {
        Object mixed = List.of("java", 7, "pattern");
        Object notList = "java";

        System.out.println(describe(mixed));
        System.out.println(describe(notList));
        System.out.println(requireStrings(List.of("a", "b")));

        try {
            requireStrings(mixed);
        } catch (IllegalArgumentException ex) {
            System.out.println("invalid=" + ex.getMessage());
        }

        List<Integer> numbers =
                new ArrayList<>(List.of(2, 3));
        System.out.println(refined(numbers));
    }
}
~~~

Run in the file's directory with JDK 17 or newer:

~~~bash
javac --release 17 GenericInstanceofLimitsDemo.java
java GenericInstanceofLimitsDemo
~~~

**Standard output:**

~~~text
list(size=3, nonblankStrings=2)
not-list
[a, b]
invalid=non-string element
array-list(sum=5)
~~~

### Line-by-line analysis

1. `describe(mixed)` receives a `List<?>` of three elements. In the loop, `"java"` and `"pattern"` match `String text` and are non-blank, while `7` does not match.
2. `describe(notList)` receives a string, not a list, and returns `not-list`.
3. `requireStrings(List.of("a", "b"))` passes two `String` checks and builds a new `List<String>`; `List.toString()` displays `[a, b]`.
4. `requireStrings(mixed)` encounters `7` and throws `IllegalArgumentException("non-string element")`; the `try/catch` prints the error message.
5. `refined(numbers)` receives a parameter of static type `List<Integer>` pointing to an `ArrayList`. The pattern `ArrayList<Integer> arrayList` is valid under casting conversion rules; `2` and `3` sum to `5`.

This run demonstrates **two separate problems**: **(a)** determining a collection's type and actually validating its elements, and **(b)** narrowing a collection's implementation type while preserving a statically known type argument.

## 7. Pattern variables are only usable when definitely matched

When a pattern matches, the new variable is initialized and scoped according to **flow scoping**.

**Valid example with `&&`:**

~~~java
if (input instanceof List<?> list && !list.isEmpty()) {
    System.out.println("size=" + list.size());
}
~~~

This snippet is in a scope containing `Object input`. Because `&&` short-circuits, the right-hand side is evaluated only if the pattern matched; `list` is then initialized.

**Valid example with a guard clause:**

~~~java
if (!(input instanceof List<?> list)) {
    throw new IllegalArgumentException("not a list");
}
System.out.println(list.size());
~~~

The line after `if` is reachable only when the pattern matched, because the failing branch throws.

**Invalid example:**

~~~java
// INTENTIONALLY INVALID: right-hand side can run when the pattern fails.
if (input instanceof List<?> list || list.isEmpty()) {
    System.out.println("checked");
}
~~~

With `||`, the right-hand side can run when the left-hand side is `false`, at which point `list` has no assigned value; therefore, the code does not compile.

Flow scoping is a **variable safety** rule, **not** a way to inspect generic type arguments. The variable `list` in the valid examples has type `List<?>`, still not `List<String>`.

## 8. Other important limitations

### 8.1. Cannot use class literals for parameterized generic types

~~~java
// INTENTIONALLY INVALID:
Class<?> c = List<String>.class;
~~~

`List<String>.class` does not exist in Java syntax; `List.class` is the valid class literal. Reflection can read generic type declarations on classes, fields, and parameters via `Type`/`ParameterizedType`, yet that **does not turn** a runtime list object into an instance tagged `List<String>` testable by `instanceof`.

### 8.2. Do not use unchecked casts to fake a non-existent check

~~~java
// Dangerous example: casting to List<String> can trigger
// an unchecked warning and does not check elements.
@SuppressWarnings("unchecked")
static List<String> unsafe(Object input) {
    return (List<String>) input;
}
~~~

If `input` is a `List<Integer>`, the cast above passes the runtime class check because only `List` remains, yet reading an element and using it as a `String` can throw `ClassCastException`. `@SuppressWarnings("unchecked")` merely **hides the warning** without adding safety checks.

**Appropriate choice:** `List<?>` + per-element checks + building a concretely typed list when the application truly needs `List<String>`.

### 8.3. A generic type on the left does not protect against heap pollution

Java verifies generic compatibility at **compile time**. If raw types, unchecked conversions, or contract-violating code are present, a variable declared as `List<Integer>` can still hold a non-`Integer` value. The `instanceof ArrayList<Integer> a` pattern in section 5 only confirms the runtime implementation class; it does not detect such content violations.

Consequently, in code handling untrusted data or bridging raw APIs, do not rely on `instanceof ArrayList<Integer>` to prove the list contains only valid integers. If element guarantees are required, validate the input data.

### 8.4. null never matches an instanceof type pattern

~~~java
Object input = null;
boolean ok = input instanceof List<?> list;
System.out.println(ok); // false
~~~

No `list` variable is initialized on the non-matching path. Testing `input instanceof List<?>` does not replace a business policy for `null`/empty inputs; decide whether to reject or accept `null` and report errors accordingly.

### 8.5. Do not use type patterns to bypass variance limits

Although `List<Integer>` and `List<Number>` are both lists and `Integer extends Number`, these generic types **have no subtype relationship** solely from the relationship between their type arguments. If you need to read various number types, `List<? extends Number>` may fit an API parameter, yet from an `Object` you cannot directly prove `List<? extends Number>` at runtime. Per-element checking remains the practical way to validate data.

## 9. Checklist for choosing a solution

| Need | Suitable approach | What to avoid |
|---|---|---|
| Only need to know if an `Object` is a list | `input instanceof List<?> list` | Unnecessarily using raw `List` |
| Need to read and process every element as `Object` | Iterate over `List<?>` | Casting the whole list to `List<String>` without checking |
| Must guarantee every element is a `String` | `element instanceof String s` in a loop, building a new `List<String>` | Using `Object instanceof List<String>` |
| Want to narrow `List<Integer>` to `ArrayList<Integer>` | Pattern `ArrayList<Integer> a` when allowed by compiler | Assuming the JVM checks every `Integer` |
| Handling JSON/external data without trusted types | Validate structure and contents with an appropriate converter | Using unchecked casts and suppressing warnings |
| Need generic metadata of a declaration | Use `Type` reflection APIs, or a library type token if appropriate | Thinking `List<String>.class` is a valid runtime class |
| Want to use a pattern variable in a conditional | Ensure control flow goes through the matched branch, typically with `&&` | Using the pattern variable on the right side of `\|\|` when possibly uninitialized |

## 10. Self-check questions

**Question 1.** `Object value = List.of("a", "b");`. Why does `value instanceof List<String> names` fail to compile?

**Answer:** The left-hand static type is only `Object`. There is no casting conversion that can verify the `String` type argument at runtime; `List<String>` is non-reifiable in this context. Use `List<?> names` and check elements if needed.

**Question 2.** What element types does `value instanceof List<?> list` prove?

**Answer:** It proves no concrete element type. It checks that the object is a `List` and enables safe interaction via the wildcard.

**Question 3.** Why can `List<Integer> numbers; numbers instanceof ArrayList<Integer> arrayList` be valid on Java 17 even though `ArrayList<Integer>` is non-reifiable?

**Answer:** The compiler already knows `Integer` from the static type `List<Integer>` and has a valid casting conversion to `ArrayList<Integer>`. Runtime checks the `ArrayList` implementation class, **not** each `Integer` element. This is a valid Java 16+ rule, not an exception making generics reified.

**Question 4.** After matching `List<?>`, can you call `list.add("x")`?

**Answer:** You should not, and the compiler forbids it because the actual element type is unknown. You can call `list.size()` or read elements as `Object`; if you need a list where `String` can be added, create a new validated `List<String>`.

**Question 5.** If `requireStrings` receives an empty list, does it return a `List<String>`?

**Answer:** Yes. No element violates the requirement, the loop finishes without error, and the method creates an empty string list. This follows the contract “every element is a string”; applications wanting a non-empty list must add a separate check.

**Question 6.** Why is `if (value instanceof List<?> list || list.isEmpty())` invalid?

**Answer:** Java evaluates the right-hand side of `||` only when the left-hand pattern fails to match, leaving `list` uninitialized. Replacing it with `&&` lets you use the variable after a match, or you can separate the checks.

**Question 7.** Does casting `(List<String>) someObject` check every element to prevent `ClassCastException`?

**Answer:** No. A generic cast from untrusted data can be *unchecked*; wrongly typed elements can trigger `ClassCastException` later. Validate contents whenever type guarantees are genuinely required.

## References

- [Java Language Specification 17, §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.6).
- [Java Language Specification 17, §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.7).
- [Java Language Specification 17, §15.20.2 — The instanceof Operator](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.20.2): compile-time compatibility rules, runtime limits, and the `List<Integer> instanceof ArrayList<Integer>` example valid since Java 16.
- [Java Language Specification 17, §14.30 — Patterns](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.30): type patterns and pattern variable scope.
- [Oracle Java 17 — Pattern Matching for instanceof](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): usage examples and flow scoping.
- [OpenJDK JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394): standard feature since Java 16.

**Key takeaway:** **`List<?>` verifies “this is a list”, not “this is a list of String”.** On Java 16+, certain patterns with non-reifiable generic types can still be valid thanks to static type information on the left-hand expression; that does not alter the nature of type erasure. For runtime data needing element-type guarantees, always inspect elements individually or apply an appropriate data validator.