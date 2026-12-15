# Causes of Heap Pollution in Java — Especially with Generic Varargs

## 1. Goal and precise definition

**Heap pollution** is a situation in which a variable of a **parameterized generic type**, such as `List<String>`, refers to an object **that does not actually have that parameterized type**. It is a term about a **loss of type safety** in a Java program; it does not mean the heap memory is physically corrupted.

Example of the gap between a type's *promise* and the *actual data*:

~~~java
List<String> names = new ArrayList<>();
// According to the declaration, every element read from names should be a String.
~~~

When code uses ordinary generics without bypassing type checks, the compiler blocks invalid statements such as `names.add(42)`. However, if a code path uses **raw types, unchecked conversions/casts, or aliases of a generic varargs array**, incompatible data or references can slip through. Only when reading according to the declared type does the program hit a `ClassCastException`.

**Lesson context:** belongs to the *safe varargs* topic in Java. The focus is on the causes of heap pollution when a varargs parameter has a **non-reifiable** type such as `List<String>...` or `T...`, while also explaining general causes so you do not mistakenly assume only varargs can cause this phenomenon.

**Expected outcomes:**

- Distinguish `heap pollution`, `unchecked warning`, `ClassCastException`, and `ArrayStoreException`.
- Understand the relationship between **type erasure**, **arrays with runtime element-type checks**, and **generic varargs**.
- Know why a `List<String>[]` array cannot be created directly, yet a `List<String>...` method can still be declared with a warning.
- Use `@SafeVarargs` according to its true nature: **the author's promise** that the body is genuinely safe, rather than an arbitrary fix.
- Know how to design APIs that avoid leaking or miswriting the varargs array, and recognize dangerous raw types and unchecked casts.

**Currency:** these generics and heap pollution rules still apply in modern Java. Examples are tested with **Java 21**; neither legacy JDK 7 nor legacy APIs are required. `@SafeVarargs` appeared in Java 7 and is widely used in currently supported Java releases.

## 2. How do generics preserve type safety, and when is it bypassed?

In safe code:

~~~java
List<String> texts = new ArrayList<>();
texts.add("Java");
// texts.add(42); // COMPILE ERROR: int is incompatible with String
String first = texts.get(0);
~~~

This snippet requires importing `java.util.ArrayList` and `java.util.List` if placed in a separate file. The type checker knows `texts` is `List<String>`, and therefore forbids adding an `Integer` to the list through that reference.

However, Java uses **type erasure** for most generic type arguments: at runtime, an `ArrayList<String>` object and an `ArrayList<Integer>` object both belong to the runtime class `ArrayList`. The JVM does not have two separate runtime classes named `ArrayList<String>` and `ArrayList<Integer>`.

The compiler leverages type information available in the source to check code, and may insert casts when reading generic values whose type information was erased. If the program compromises data correctness via an *unchecked* path or an aliased array, the error may only appear **on read**, not necessarily at the statement causing pollution.

### Common example: mixing raw types with generics

~~~java
List<String> names = new ArrayList<>();
List raw = names;           // raw type: loses the String type argument
raw.add(42);                // unchecked call; corrupts the data
String name = names.get(0); // May throw ClassCastException
~~~

This is an **unsafe illustrative snippet**, not recommended code. `raw.add(42)` triggers a compiler warning when appropriate lint flags are enabled. The actual list object holds an `Integer` while the `names` reference is still declared as `List<String>`; that is a path causing heap pollution, and the subsequent read as `String` can fail.

**Key point:** heap pollution may already have occurred **before** any exception is thrown. `ClassCastException` is a common **symptom**, not the definition of heap pollution. If the data is never read through an incompatible type, the pollution can still exist without producing an observable error.

## 3. Why do generic varargs risk heap pollution?

### 3.1. Varargs is implemented through an array

When writing a method:

~~~java
static void process(List<String>... groups) {
    // groups has array form: List<String>[] in source.
}
~~~

this is an **illustrative method declaration**. The `...` lets callers pass multiple separate arguments, but inside the method the `groups` parameter behaves like an **array**.

Java has two different type mechanisms:

| Mechanism | What happens |
| --- | --- |
| Java arrays, e.g., `String[]` | Know their **component type** at runtime, and can reject invalid writes with `ArrayStoreException` |
| Generics, e.g., `List<String>` | Type parameter `String` is not retained in full at runtime due to type erasure |
| Generic varargs `List<String>...` | Source sees `List<String>[]`, but the runtime array's component type is `java.util.List`, not a reified `List<String>` type |

The `List<String>` type is **non-reifiable**: information about the `String` parameter is incomplete at runtime. Therefore, the varargs array can be viewed through a supertype reference such as `Object[]`; array element checking only sees `List` and cannot distinguish `List<String>` from `List<Integer>`.

### 3.2. Why is `new List<String>[2]` invalid?

~~~java
// INTENTIONALLY INVALID:
List<String>[] values = new List<String>[2];
~~~

This is a **negative compile example**. Java does not allow directly creating an array with a **non-reifiable** generic component type such as `List<String>`. The compiler reports the core error:

~~~text
error: generic array creation
~~~

This restriction prevents a false illusion of safety: the runtime array cannot fully verify the `String` parameter of each `List` added to it. Yet the language still permits generic varargs declarations with an **unchecked warning**, because some varargs methods only read data and can genuinely be implemented safely.

### 3.3. Aliasing via `Object[]` and unblocked invalid writes

Look at the core of the scenario:

~~~java
static String unsafeFirst(List<String>... groups) {
    Object[] alias = groups;  // Array reference can be upcast to Object[]
    alias[0] = List.of(42);   // Runtime component type is List: accepted
    return groups[0].get(0); // Expects String here, but finds Integer
}
~~~

This is an **illustrative method with unsafe behavior**, which must be placed in a class that imports `java.util.List`. The assignment `alias[0] = List.of(42)` **does not** throw `ArrayStoreException`, because the `List<Integer>` object is still a `java.util.List` at runtime. Yet `groups[0]` (per declaration) has type `List<String>` and points to a `List<Integer>`. When returning the first value as `String`, the compiler-inserted check/cast results in **`ClassCastException`**.

This is a classic example of heap pollution caused by **aliasing an array with non-reifiable elements through a non-generic supertype array**.

**Do not confuse this with modifying the original list:** the assignment above **replaces the reference at index 0 of the varargs array**; it does not mutate the contents of the `List.of("hello")` list the caller passed in. The problem is that the array slot no longer holds a proper `List<String>` as promised by the method signature.

## 4. Complete Java 21 example: safe and unsafe paths

Create the file `src/main/java/demo/HeapPollutionExample.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.List;

public final class HeapPollutionExample {
    private HeapPollutionExample() {}

    @SafeVarargs
    static <T> List<T> merge(List<T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<T> group : groups) {
            result.addAll(group);
        }
        return List.copyOf(result);
    }

    static String unsafeFirst(List<String>... groups) {
        System.out.println("component=" +
                groups.getClass().getComponentType().getTypeName());
        Object[] alias = groups;
        alias[0] = List.of(42);
        return groups[0].get(0);
    }

    public static void main(String[] args) {
        System.out.println("safe=" + merge(List.of("Java"), List.of("21")));

        try {
            System.out.println("unsafe=" + unsafeFirst(List.of("hello")));
        } catch (ClassCastException ex) {
            System.out.println("unsafe=ClassCastException");
        }

        String[] text = {"ok"};
        Object[] arrayAlias = text;
        try {
            arrayAlias[0] = 42;
        } catch (ArrayStoreException ex) {
            System.out.println("array=ArrayStoreException");
        }
        System.out.println("text=" + text[0]);
    }
}
~~~

In the directory containing `src/`, use a JDK capable of compiling at Java 21 level:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/HeapPollutionExample.java
java -cp out demo.HeapPollutionExample
~~~

**Important note:** `javac` **compiling successfully with unchecked warnings is expected** because the program intentionally contains an unsafe varargs method. This is not a warning-free production example. On JDK 21, two groups of messages appear during testing:

~~~text
warning: [unchecked] Possible heap pollution from parameterized vararg type List<String>
warning: [unchecked] unchecked generic array creation for varargs parameter of type List<String>[]
~~~

The path, line numbers, and diagnostic formatting may vary by compiler/JDK. The first warning pertains to the **method declaration** with a non-reifiable element type; the second pertains to the **call site** creating the array for that varargs parameter. Because `merge` is verified safe and annotated with `@SafeVarargs`, it does not emit the corresponding warnings.

**Exact stdout:**

~~~text
safe=[Java, 21]
component=java.util.List
unsafe=ClassCastException
array=ArrayStoreException
text=ok
~~~

### Output explanation

**`safe=[Java, 21]`:** `merge` only iterates over the passed `List<T>` instances, appends their data to a new `ArrayList<T>`, and returns an unmodifiable copy via `List.copyOf(...)`. It does not overwrite the varargs array and does not let the array escape. `@SafeVarargs` here is a well-founded commitment. `List.copyOf` has existed since Java 10 and `List.of` since Java 9; the entire program is tested on Java 21.

**`component=java.util.List`:** the runtime elements of the varargs array have type `List`; the JVM does not retain the generic `String` argument in the component type.

**`unsafe=ClassCastException`:** `alias[0] = List.of(42)` successfully writes a `List<Integer>` into the array; reading it back through `List<String>` causes a failed cast from `Integer` to `String`. In this code, the string concatenation `"unsafe=" + ...` does not print a partial line before the exception is caught; Java must evaluate `unsafeFirst(...)` to compute the argument to `println`.

**`array=ArrayStoreException`:** unlike a `List[]` array, a real `String[]` array has runtime component type `String`. `Object[]` can alias it due to array covariance, but when assigning an `Integer`, the runtime store check catches the mismatch immediately.

**`text=ok`:** writing into the `String[]` array was rejected, so the original element remained unchanged.

**Error perspective:** the program illustrates two different ways type violations are detected: `ArrayStoreException` immediately when writing into a reifiable array; `ClassCastException` later when reading data from a polluted generic reference.

## 5. Common causes of heap pollution

The JLS describes two categories of mechanisms leading to heap pollution: operations lacking type guarantees that produce **unchecked warnings**, and **aliasing an array with a non-reifiable component type through a raw/non-generic supertype array reference**.

| Cause | Code or scenario | Why it is unsafe |
| --- | --- | --- |
| **Raw types** | `List raw = typedList`, then `raw.add(wrongValue)` | Loses generic type parameter checks at write time |
| **Unchecked conversion** | Assigning a raw `List` to `List<String>` | The compiler cannot verify all elements are `String` |
| **Unchecked cast** | Casting a reference lacking generic info to `List<String>` | Runtime cast typically checks only the erased `List` class |
| **Non-reifiable generic varargs** | `List<String>... values`, `T... values` | Runtime array elements do not carry the full generic type argument |
| **Aliasing varargs array via supertype** | `Object[] a = values; a[0] = List.of(42);` | Runtime checks `List`, without distinguishing `List<Integer>` from `List<String>` |
| **Letting the varargs array escape** | Returning or storing the `List<T>[]` array reference for external code | External code may perform invalid writes later, outside the method's review scope |
| **Misplaced warning-hiding annotation** | `@SafeVarargs` on a method that actually pollutes the array | The annotation only suppresses warnings; it does not fix the invariant |

### 5.1. An unchecked cast does not turn data into the right type

For example, validating `List<String>` from an untyped object is an API design problem that cannot be solved simply by arbitrary casting:

~~~java
Object fromExternalSource = List.of(42);
// Casting to List<String> via erasure can slip past type checking;
// reading elements afterward may throw ClassCastException.
~~~

This is an illustrative snippet, not a recommended casting recipe. In real code, **validate each element** against a schema or use an API/parser with proper type information, rather than overusing `(List<String>)` or placing `@SuppressWarnings("unchecked")` over a broad block.

### 5.2. Non-reifiable does not mean every generic is buggy

An ordinary `List<String>` **does not cause heap pollution** merely because `String` is erased. Generics still protect operations wherever the compiler has full type information.

Problems arise when code opens a "shortcut" bypassing those checks, such as a raw reference, unchecked cast/conversion, or varargs array alias followed by writing an incompatible element. `List<String>...` itself creates **risk and warnings**, yet a **safely read-only** method does not necessarily cause pollution at runtime.

Additionally, `List<?>` is a *reifiable* case under JLS §4.7 because all type arguments are unbounded wildcards; this type does not allow assuming elements are `String`. That shows "having angle brackets `<>`" is not enough to conclude a type is non-reifiable.

## 6. `@SafeVarargs`: a safety promise, not a bug fix

`@SafeVarargs` is an annotation in `java.lang`, present since Java 7. It informs the compiler that **the author guarantees the method/constructor body performs no dangerous operations on the varargs parameter**. When applied validly, the annotation can suppress unchecked warnings regarding the non-reifiable varargs parameter type at both the **declaration** and **call sites**.

**It does not verify safety on behalf of the developer and does not fix mistyped data at runtime.** In the runnable example, we only used `@SafeVarargs` on `merge`, **not** on `unsafeFirst`.

### 6.1. Where can it be applied?

Java 21 allows applying `@SafeVarargs` on:

- Constructors with a varargs parameter.
- `static` methods with varargs.
- `final` instance methods with varargs.
- `private` instance methods with varargs (added in Java 9).

It cannot be placed on fixed-arity methods or overridable instance methods. Do not annotate a method just because it has `...`; if the varargs element is a reifiable type like `String`, no such warning needs to be suppressed anyway.

### 6.2. Checklist before using `@SafeVarargs`

1. Does the body write values **of the wrong generic type** into the varargs array? If yes, **unsafe**.
2. Does it cast/alias the varargs array to `Object[]`, a raw array, or a supertype array and assign incompatible elements? If yes, **unsafe**.
3. Does it return or store the varargs array so code outside the method can perform invalid writes? If yes, redesign or carefully analyze ownership/aliasing; **do not claim it is safe**.
4. Does the method only iterate, read elements per the generic contract, or copy data into a properly typed collection without leaking the array? That is usually an **appropriate case**.
5. Does it reuse the caller's varargs array? In calls passing an existing array, aliasing can cause side effects to affect the caller as well; evaluate both call forms: `f(a, b)` and `f(array)`.

**Example of a semantically wrong annotation**:

~~~java
@SafeVarargs // INCORRECT: annotation hides warnings, method remains unsafe
static void dangerous(List<String>... lists) {
    Object[] alias = lists;
    alias[0] = List.of(42);
}
~~~

This is purely a counterexample, **never to be used as an implementation**. The compiler does not necessarily detect and report an error for a dishonest annotation. Heap pollution can still occur.

### 6.3. `@SuppressWarnings` is not a complete replacement

`@SuppressWarnings("unchecked")` typically only affects warnings within the scope of the annotated code; `@SafeVarargs` also affects warnings at the **call sites** of the varargs method per the JLS. Whichever annotation you use, you must verify that the code itself is actually safe.

Do not place `@SuppressWarnings({"rawtypes", "unchecked"})` on an entire class just for a clean build. Fix the raw types, redesign the API, or isolate and explain a genuinely verified conversion if unavoidable.

## 7. Lower-risk API design approaches

### 7.1. Prefer typed collections when the caller already has a dataset

If the caller already has a list of lists, accept a clearly typed collection instead of forcing the caller to convert it into a generic varargs array:

~~~java
static List<String> flatten(List<? extends List<String>> batches) {
    List<String> result = new ArrayList<>();
    for (List<String> batch : batches) {
        result.addAll(batch);
    }
    return List.copyOf(result);
}
~~~

This is an illustrative method (requires importing `List` and `ArrayList`). Callers can pass `List.of(List.of("A"), List.of("B"))`; the compiler checks the types without creating a `List<String>[]` array. This option is often better when the number of inputs is dynamic.

### 7.2. If generic varargs must be kept, keep array usage tightly scoped

For a convenience API like `merge(List<T>... groups)` in the complete program:

- Read each element according to the declared generic type.
- Do not cast the array to `Object[]` and insert a `List` of a different type.
- Do not publish the array via fields, return values, callbacks, or an API that writes uncontrolled contents.
- If long-term storage is needed, make a **copy** in an owned collection/object; do not retain a reference to the varargs array that other code might modify.
- Only add `@SafeVarargs` after reviewing all paths that might write to or leak the reference.

### 7.3. Use `-Xlint` to see warnings, not treat them as decorative errors

For the intentionally unsafe example:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:unchecked -d out src/main/java/demo/HeapPollutionExample.java
~~~

JDK 21 warns at the `unsafeFirst` declaration and at the call requiring creation of a non-reifiable varargs array. In real projects, enabling compiler warnings in CI helps spot paths that may bypass type safety. A safely implemented generic varargs method still emits a declaration warning before being verified and annotated; a warning is a **signal to inspect**, not conclusive proof that a runtime error will occur.

### 7.4. Do not assume `var` or the diamond `<>` itself causes heap pollution

~~~java
var strings = new ArrayList<String>();
List<String> names = new ArrayList<>();
~~~

Declarations with proper generic types and no raw/unchecked conversions do not by themselves cause heap pollution. Type inference features (`var`, diamond) make code concise while still obeying static type checking. The core issue lies in **bypassing or losing** generic constraints, not in writing fewer characters.

## 8. Distinguishing errors and warnings

| Concept | When does it appear? | Meaning |
| --- | --- | --- |
| `unchecked warning` | **Compile time** when generic type safety cannot be verified | Risk signal; does not by itself prove runtime heap pollution occurred |
| `heap pollution` | State where a **reference/data violates its promised generic parameter** | May exist before any exception is thrown |
| `ClassCastException` | **Runtime**, when data is cast/read as an incompatible type | Common consequence of pollution, though it has other causes too |
| `ArrayStoreException` | **Runtime**, on writing a wrong element into an array with a reifiable runtime component type | Blocks type mismatches immediately on write, unlike generic erasure |
| `generic array creation` | **Compile-time error** for `new List<String>[...]` | Java forbids direct creation of non-reifiable generic arrays |
| `@SafeVarargs` | Annotation with compile-time placement rules | Author's promise suppressing related warnings, not a runtime guarantee |

**Debugging tip:** If a `ClassCastException` occurs when reading a `List<String>`, do not fix only the read site. Trace back every place that could **write** or **pass/cast unchecked** into the list and its surrounding array. In generic varargs, look for code such as `Object[] alias = groups`, array element mutations, returning the array, or storing the array in a field.

## 9. Practice exercises and answers

**Exercise 1.** Why might `Object[] alias = groups; alias[0] = List.of(42);` not throw `ArrayStoreException` when `groups` is a `List<String>[]` created by varargs?

**Answer:** The runtime array has component type `List`, because the `String` parameter was erased. `List.of(42)` is still a `List` at runtime; the array store check does not know it holds `Integer` elements.

**Exercise 2.** In the example above, why does the program throw `ClassCastException` at `return groups[0].get(0);`?

**Answer:** The source signature promises `List<String>`, so the read value must be used as a `String`. However, the array slot was replaced with a `List<Integer>`, so the value `42` cannot be cast to `String`.

**Exercise 3.** A method takes `List<String>...` and only reads the lists without mutating the array. Does it necessarily cause pollution?

**Answer:** No. Non-reifiable varargs introduces a **risk/warning**, not a guarantee that every call will be polluted. If the implementation is genuinely safe and meets the method/constructor rules, `@SafeVarargs` can express that commitment.

**Exercise 4.** Should `@SafeVarargs` be added to `dangerous` to make the warning disappear without changing the code?

**Answer:** No. The annotation does not patch type safety; the code can still cause heap pollution and runtime errors. Remove the invalid write or change the design first, then consider the annotation.

**Exercise 5.** Why is `new List<String>[2]` a compile error while `List<String>...` can be declared?

**Answer:** Java forbids directly creating arrays with non-reifiable component types. Generic varargs is a supported syntax that creates an array for calls, accompanied by unchecked warnings so authors control the risk.

**Exercise 6.** When you already have `List<List<String>> batches`, is it necessary to convert it into `List<String>[]` to call a processing API?

**Answer:** No. Designing the method to accept a collection, such as `flatten(List<? extends List<String>> batches)`, is usually simpler and preserves better type checking for dynamic inputs.

**Exercise 7.** With `List<String> names = new ArrayList<>()`, does merely calling `names.add("A")` and `names.get(0)` create heap pollution on its own?

**Answer:** No. Generic type inference is accurate and valid operations are checked by the compiler. A type-safety bypass (raw/unchecked/unsafe array aliasing...) is needed to introduce the pollution risk learned here.

## 10. Code review checklist

- [ ] Find varargs declarations with non-reifiable component types: `T...`, `List<String>...`, or nested generics.
- [ ] Check paths that **write**, **alias**, **return**, or **store** the varargs array parameter.
- [ ] Identify any raw types, unchecked conversions/casts, or warning-suppression blocks.
- [ ] Understand runtime array types and the limits of type erasure; do not expect `ArrayStoreException` to check generic parameters.
- [ ] Do not apply `@SafeVarargs` if the method can still write wrong generics or expose the array to uncontrolled code.
- [ ] Consider a typed-collection API if callers already hold collection data.
- [ ] Enable `-Xlint:unchecked`/`-Xlint:all` and inspect the reason behind each warning.
- [ ] Clearly separate **intentionally unsafe illustrative code** from production code, and test read scenarios that trigger `ClassCastException` when demonstrating.
- [ ] Do not treat silencing warnings with an annotation as proof that the program is safe.

**Official references still applicable to modern Java:**

- [JLS SE 21 §4.12.2 — Variables of Reference Type / Heap Pollution](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.12.2): definition and paths leading to heap pollution.
- [JLS SE 21 §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.7): types with complete runtime information.
- [JLS SE 21 §9.6.4.7 — `@SafeVarargs`](https://docs.oracle.com/javase/specs/jls/se21/html/jls-9.html#jls-9.6.4.7): annotation usage scope and impact on warnings.
- [Javadoc Java 21 — SafeVarargs](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/SafeVarargs.html): programmer's promise and unsafe array aliasing example.
- [Dev.java — Type Erasure](https://dev.java/learn/language/fp/generics/type-erasure/): why generics are non-reifiable and risks of unchecked operations.

**Conclusion:** Heap pollution does not occur simply because code uses generics or varargs; it occurs when a path causes a **generic reference to hold a value that no longer obeys its promised type parameter**. With generic varargs in particular, the combination of runtime arrays and type erasure creates opportunities for invalid writes via an `Object[]` alias. Make the API and implementation type-safe first, and use `@SafeVarargs` only when your commitment is genuinely proven.