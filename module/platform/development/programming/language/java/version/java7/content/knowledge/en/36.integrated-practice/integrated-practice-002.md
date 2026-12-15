# Reviewing Generics, Varargs, and Type-Safety Warnings in Java

## 1. Practice Objective

When reviewing a Java program, the goal is not merely "making it compile", but ensuring that **data actually obeys its type contract**. A `List<String>` must not hold an Integer due to an unchecked cast; a method accepting `List<T>...` must not silently corrupt the type of the varargs array; and an `unchecked` warning should not be hidden before the author understands its root cause.

This lesson combines three topics that still apply to **Java 17+ and modern JDKs**:

1. **Generics** enable compile-time type checking, but Java uses **type erasure**, so at runtime full knowledge of the type parameter `T` is usually unavailable.
2. **Varargs** allow accepting a variable number of arguments, but are implemented using **arrays**. Arrays with non-reifiable element types are where **heap pollution** can occur.
3. **Type-safety warnings** from `javac`, especially `unchecked`, `varargs`, and `rawtypes`, must be investigated, fixed at the source, and verified.

Examples use current APIs: `List.of`, `List.copyOf`, `Class.cast`, `@SafeVarargs`, `@SuppressWarnings`, and `-Xlint`. No external libraries, internal APIs, or obsolete techniques are needed.

After this lesson, you will be able to read warnings, choose the exact generic/wildcard type, pinpoint where type evidence is lost, prove whether a varargs method is safe to annotate, isolate unchecked casts, and run a Java example free of related type warnings.

## 2. Generics and Type Erasure: Understanding What the Compiler Knows

With generics, the compiler guards adding and reading the right element type:

```java
// Illustrative snippet; import java.util.List and java.util.ArrayList.
List<String> names = new ArrayList<>();
names.add("An");
String first = names.get(0);
// names.add(42); // Does not compile: Integer is incompatible with String.
```

This is a **static** check. At runtime, `ArrayList<String>` and `ArrayList<Integer>` are both instances of class `ArrayList`; parameter info `String`/`Integer` is largely erased (*type erasure*).

Consequently:

- `value instanceof List<?>` is valid: runtime recognizes that the object is a `List`.
- `value instanceof List<String>` is invalid because runtime cannot verify the `String` type argument of individual elements via that check.
- `(List<String>) unknownObject` can trigger an **unchecked cast** warning. Runtime may only check class `List`, not each element; a `ClassCastException` may surface **later** on a read.
- A `List<?>` allows reading elements as `Object`, while the compiler forbids adding arbitrary elements because the actual element type is unknown.
- `List<?>` differs from `List<Object>`: a `List<String>` can be assigned to `List<?>`, but cannot be assigned to `List<Object>`.

A **raw type** such as `List values` loses the type constraints generics provide. Raw types can still appear at integration boundaries with legacy code or untyped APIs, but should not be allowed to propagate across application layers.

Intentionally broken example:

```java
List raw = new ArrayList();
raw.add(42);
List<String> words = raw; // Unchecked conversion.
String word = words.get(0); // ClassCastException at runtime.
```

This snippet is for recognizing the bug. Do not patch it by putting `@SuppressWarnings("unchecked")` on the entire class. Find the boundary where type information is lost and validate the data before turning it into `List<String>`.

## 3. Reifiable vs. Non-Reifiable: Why Generic Arrays Are Dangerous

A **reifiable** type can be fully represented and checked at runtime according to Java rules. `String`, `String[]`, raw `List`, and `List<?>` are reifiable examples. `List<String>` and a regular generic type parameter `T` are **non-reifiable**.

A Java array checks element types using runtime information; a generic collection does not carry full type arguments for such checks. Therefore:

```java
String[] names = new String[3];           // Valid.
// List<String>[] groups = new List<String>[3]; // Generic array creation error.
List<?>[] unknownGroups = new List<?>[3]; // Type-valid.
```

This is an illustrative snippet. `List<?>[]` only establishes that components are `List` instances with unknown type arguments; it does **not** automatically guarantee elements inside each List are `String`.

When declaring `List<String>... groups`, the compiler treats the final parameter as an array; when passing multiple arguments, a runtime array of type `List[]` can be created. That array can verify elements are `List`, but **cannot verify** the `String` type argument. This explains why a varargs declaration or call with a non-reifiable type typically produces warnings.

## 4. Which `javac` Warnings to Prioritize?

Enable compiler warnings immediately during review:

```bash
javac -encoding UTF-8 -Xlint:unchecked,varargs,rawtypes YourClass.java
```

Replace `YourClass.java` with the actual filename. These are standard `javac` options, not an external analysis library.

| Warning | Common situation | What to look for |
| --- | --- | --- |
| `unchecked` | Casting `Object` to `List<String>`; assigning raw `List` to typed list; generic call lacking type evidence | Compiler cannot prove data matches the type parameter |
| `varargs` | Body of a method with non-reifiable varargs, especially unsafe array aliasing | Possible heap pollution or varargs method misusing its contract |
| `rawtypes` | Declaring `List`, `Map`, `Class` without type arguments | Loss of type checking, often leading to unchecked operations |
| `cast` | Redundant cast | Simplification opportunity, not synonymous with heap pollution |
| `deprecation` | Using deprecated APIs | API compatibility concern, to check separately against current docs |

`-Xlint:all` enables all compiler warnings supported by that `javac` version. `-Werror` fails the build when warnings remain; before enabling it in CI, resolve existing warnings and define an exception policy.

**How to read warnings responsibly:** identify the file, line, and inferred type, trace backward to where data is created, cast/assigned, and read; fix the type contract and recompile. A warning can appear at the **caller** while the real defect lives inside the `varargs` implementation.

## 5. Bounded Wildcards: Fixing Generic Invariance Errors

Even though `Integer extends Number`, `List<Integer>` is **not a subtype** of `List<Number>`:

```java
List<Integer> ints = List.of(1, 2);
// List<Number> nums = ints; // Does not compile.
```

If this assignment were allowed, a user of `nums` could insert a `Double` into a list originally created to hold `Integer`. Java generics use **invariance** to prevent that.

Apply **PECS — Producer Extends, Consumer Super** when an API has a clear data flow direction:

- `List<? extends Number>` is a **source (producer)**: elements can be read as `Number`, but an arbitrary `Number` cannot be added because the actual element type may be a narrower subtype.
- `List<? super Integer>` is a **sink (consumer)**: `Integer` values can be added, while reading only guarantees `Object`.
- `List<?>` is a list of unknown elements, suited for inspecting/iterating before conversion.
- `<T>` and `List<T>` fit when **the same type `T`** must be constrained across multiple parameters or the return type.

Example:

```java
// Snippet inside a class importing java.util.List.
static void appendIntegers(
        List<? super Integer> target,
        List<? extends Integer> source) {
    for (Integer value : source) {
        target.add(value);
    }
}
```

Source can be `List<Integer>`, target can be `List<Number>` or `List<Object>`. No raw types, casts, or suppressions are needed. If a method both reads and writes under the same type constraint, a generic `<T>` may be clearer than wildcards; PECS is a design guideline, not a rule to replace every parameter with a wildcard.

## 6. Varargs Are Arrays: When Does Heap Pollution Occur?

For example, `int...` is element-type safe because `int[]` has appropriate runtime checks:

```java
static int sum(int... numbers) {
    int total = 0;
    for (int n : numbers) total += n;
    return total;
}
// sum(1, 2, 3) or sum(new int[]{1, 2, 3}).
```

The risk lies in non-reifiable element types such as `List<String>...`:

```java
// Snippet that can produce a warning because List<String> is non-reifiable.
static void printGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
```

Not every warning means the method already corrupts data. Check whether it **writes into the array, exposes the array, or aliases it so other code writes the wrong type**.

The example below is **intentionally unsafe** to reveal the exact mechanism:

```java
import java.util.List;

class UnsafeVarargs {
    static void corrupt(List<String>... strings) {
        Object[] alias = strings;
        alias[0] = List.of(42);
        String first = strings[0].get(0);
        System.out.println(first);
    }

    public static void main(String[] args) {
        corrupt(List.of("hello"));
    }
}
```

This is an anti-pattern example and **should not be used in applications**. The compiler may warn at both the declaration and the call site. At runtime, reading `strings[0].get(0)` throws `ClassCastException` because:

1. The runtime array holding the Lists has component type `List`, which cannot verify the `String` type argument.
2. `Object[] alias = strings` creates another reference alias to the same array (via array reference covariance).
3. `alias[0] = List.of(42)` passes the runtime array store check because the object is a `List`.
4. The static type of `strings[0]` is still treated by the compiler as `List<String>`, yet at runtime it contains an `Integer`. This is **heap pollution**.

The failure surfaces at step 4, but **the source of the defect is at step 3**. A warning at a call site may reflect risk inside the method implementation rather than something the caller should be forced to suppress.

During an audit, check for `Object[]` aliases, raw collections, unchecked casts, generic arrays stored in fields/statics, returned varargs arrays, and methods passing mutable data across boundaries that callers can still mutate.

## 7. `@SafeVarargs`: A Promise, Not a Runtime Check

`@SafeVarargs` is used when the author **has proven** that the method/constructor implementation does not handle its non-reifiable varargs parameter in a type-unsafe way. The annotation suppresses certain unchecked warnings at both declaration and call sites, but **does not make a method automatically safe**.

In Java 17+ and current JDKs, `@SafeVarargs` is only valid on constructors with varargs or varargs methods that are `static`, `final`, or `private`. Normally overridable instance methods cannot be annotated this way. Putting it on a non-varargs method is also a compile error.

To judge whether `@SafeVarargs` is warranted:

- Do not assign wrongly typed elements into the varargs array (even via an `Object[]` alias).
- Do not return the varargs array or retain it where other code can mutate it.
- Do not perform unproven unchecked casts on elements or nested collections.
- When copying into a new collection, preserve the generic `T` or wildcard constrained by the compiler.
- Do not confuse **type safety** with **thread safety**; references to mutable objects still need separate contracts.

Reasonable example:

```java
// Snippet: requires importing List, ArrayList, and Objects.
@SafeVarargs
static <T> List<T> snapshot(List<? extends T>... groups) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> group : groups) {
        result.addAll(Objects.requireNonNull(group));
    }
    return List.copyOf(result);
}
```

The method only **reads** the incoming lists and array, returning a **new List**; it neither writes to nor exposes the varargs array. `List.copyOf` (Java 10+) produces an unmodifiable collection and rejects null elements. It **does not deep-copy** mutable objects held inside.

Do not place `@SafeVarargs` on `corrupt` in the earlier example: it would hide a useful warning while the dangerous behavior remains unchanged. The compiler may emit additional warnings when an annotated method body contains unsafe operations; fix the implementation. With `String...`, the element type is reifiable, so the annotation is usually unnecessary and may produce a redundant warning.

**Distinction:** `@SafeVarargs` is an assertion about the varargs method's behavior and affects call sites too. `@SuppressWarnings("unchecked")` merely tells the compiler to ignore a warning category within the annotated scope. The two annotations are not interchangeable.

## 8. When Is `@SuppressWarnings("unchecked")` Warranted?

Prefer **eliminating the cause of the warning**. If a reflection API genuinely cannot express a runtime relationship in compile-time generics, suppression can be placed on the **narrowest possible scope**, accompanied by rationale, contract checks, and tests.

Illustrative example with a type token:

```java
// Snippet inside a Java class.
static <T> T[] newArray(Class<T> componentType, int length) {
    @SuppressWarnings("unchecked")
    T[] result = (T[]) java.lang.reflect.Array.newInstance(
            componentType, length);
    return result;
}
```

The cast to `T[]` cannot be fully proven by the compiler due to type erasure. However, `Array.newInstance(componentType, length)` constructs an array with the exact runtime element type specified by a trusted type token. If the caller violates the contract with a raw/unchecked `Class`, that guarantee no longer holds.

Before deciding to suppress, see if you can:

1. Return `List<T>` instead of `T[]` when an array is not required.
2. Use a concretely typed array generator, such as `names.toArray(String[]::new)`.
3. Replace casting an entire `List` with **per-element validation** via `Class<T>.cast`.
4. Parameterize APIs with generics at boundaries instead of letting raw types spread through the project.
5. Write tests with wrongly typed data to prove **checking actually happens**.

If suppression is retained, place it right on a single cast/declaration, never on an entire class or package. Do not use broad `@SuppressWarnings({"unchecked", "varargs"})` solely to achieve a "green" build.

## 9. Checking `List<?>` at Boundaries with `Class.cast`

Suppose a parser returns `List<?>` while business logic needs `List<String>`. A direct cast `(List<String>) value` usually only verifies the outer object is a `List`. A safer approach:

```java
// Snippet: requires importing java.util.List and ArrayList.
static <T> List<T> checkedCopy(List<?> source, Class<T> type) {
    List<T> result = new ArrayList<>();
    for (Object element : source) {
        result.add(type.cast(element));
    }
    return result;
}
```

`Class.cast` checks **each element** at runtime. If a `String` is expected and an `Integer` is present, the error is caught right at the adapter boundary instead of allowing polluted data deep into the system.

Some limitations to understand:

- `Class.cast(null)` returns null; if the contract disallows null, use `Objects.requireNonNull` during validation.
- `String.class` verifies Strings, whereas `List.class` **cannot** verify every element inside a nested `List<String>`. Each level must be checked according to the schema.
- `Collections.checkedList(list, String.class)` is a wrapper checking additions performed through that view. It **does not retroactively scan** bad elements already in the backing list and does not prevent another alias from modifying the backing list directly.
- `List.copyOf` yields a new unmodifiable collection, but does not verify nested generics and does not deep-copy mutable objects.

For untrusted boundary data, **validate + copy** usually yields a clearer contract than an unchecked cast.

## 10. Runnable Program: GenericVarargsAudit.java

This example combines all three techniques: directional wildcards, justified `@SafeVarargs`, and per-element type checking with **zero unchecked casts**.

Save exactly as **`GenericVarargsAudit.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class GenericVarargsAudit {
    private GenericVarargsAudit() {
    }

    static void appendIntegers(
            List<? super Integer> target,
            List<? extends Integer> source) {
        for (Integer n : source) {
            target.add(n);
        }
    }

    @SafeVarargs
    static <T> List<T> snapshot(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(Objects.requireNonNull(group));
        }
        return List.copyOf(result);
    }

    static <T> List<T> checkedCopy(List<?> source, Class<T> type) {
        List<T> result = new ArrayList<>();
        for (Object element : source) {
            result.add(type.cast(element));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Number> numbers = new ArrayList<>();
        appendIntegers(numbers, List.of(1, 2, 3));
        System.out.println("numbers=" + numbers);

        List<String> letters =
                snapshot(List.of("A"), List.of("B", "C"));
        System.out.println("snapshot=" + letters);

        List<String> checked =
                checkedCopy(List.of("x", "y"), String.class);
        System.out.println("checked=" + checked);

        try {
            checkedCopy(List.of("x", 42), String.class);
        } catch (ClassCastException ex) {
            System.out.println("rejected="
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Compile and run on **Java 17+**:

```bash
javac -encoding UTF-8 -Xlint:unchecked,varargs,rawtypes GenericVarargsAudit.java
java GenericVarargsAudit
```

**Exact stdout:**

```text
numbers=[1, 2, 3]
snapshot=[A, B, C]
checked=[x, y]
rejected=ClassCastException
```

The program was verified under **JDK 24 in JShell** with the same methods and core logic; the output above matches the expected values. All APIs used in the code exist in Java 17. There are no threads or non-deterministic I/O; List element order matches insertion order.

### Explaining the output

- `appendIntegers` reads from `List<? extends Integer>` and adds `Integer` values to `List<? super Integer>`. The target `List<Number>` can hold `Integer` elements without losing type safety.
- `snapshot` accepts `String` groups, the compiler infers `T`, reads only from the varargs array, and constructs a new list. The `@SafeVarargs` annotation fits the implementation. `List.copyOf` produces an unmodifiable snapshot.
- `checkedCopy` receives a `List<?>` source and validates each element with `String.class.cast`. When encountering `Integer`, `ClassCastException` is thrown right at the check and caught to print the expected message.

If `List.of("x", 42)` is replaced with `List.of("x", "y")`, the check throws no exception. To permit nulls, a dedicated contract must be designed; `List.of` and `List.copyOf` reject nulls.

## 11. Reviewing a Real-World Project

A review pass can follow this sequence:

**Step 1 — Enable and collect warnings.** Use `javac -Xlint:unchecked,varargs,rawtypes` or configure the corresponding options in Gradle/Maven compiler tasks. Record file, line, warning key, inferred types, and related callers. If using `-Xlint:all`, classify unrelated warnings while preserving original output for review.

**Step 2 — Locate points where type information is lost.** Trace raw `List`/`Map`, casts from `Object` to generic collections, non-reifiable varargs declarations, `Object[]` array aliases, `T[]` arrays, fields retaining arrays, and suppressions. Find where data is **written improperly** rather than only patching the line throwing `ClassCastException`.

**Step 3 — Fix API design.** Choose `List<T>`, `List<?>`, `? extends T`, or `? super T` as appropriate. When accepting external data, build an adapter that validates each element and returns a typed collection. If an API requires multiple groups and varargs adds complexity, consider switching to `Collection<? extends T>` or clearly named overloads.

**Step 4 — Verify every `@SafeVarargs`.** Being a valid `static`/`final`/`private` method or constructor for the annotation is **not enough**: inspect the method body to confirm no heap pollution, no retaining/exposing the array, and no mis-typed writes via aliases. Only annotate once technically justified.

**Step 5 — Narrow genuinely necessary suppressions.** If an unavoidable reflection cast remains, apply `@SuppressWarnings("unchecked")` on the exact local variable or small method, documenting the invariant. Test with invalid types, nulls, empty inputs, subtypes, and multiple elements.

**Step 6 — Recompile and run tests.** Compare warnings before and after, ensuring warnings disappeared because the root causes were fixed. When changing public method signatures, check call sites, type inference, overload resolution, source/binary compatibility, and tests.

Do not treat **zero warnings** as proof that every object is properly typed if raw types, suppressed unchecked casts, or unvalidated external data still exist in the codebase.

## 12. Typical Review Scenarios

### A. Parser returns an untyped list

The API returns `Object` or `List<?>`; the service expects `String`. Check the outer object with `instanceof List<?>`, then check each element via `String.class.cast`, creating a new `List<String>`. Do not cast the whole collection to `List<String>` just because the first sample input looks right.

### B. Method accepts multiple `List<Report>...`

Read the implementation to see if it ever stores/returns the array, assigns it to `Object[]`, or passes it somewhere externally writable. If it only iterates and copies validly typed data, consider `@SafeVarargs` when the method qualifies. If groups must be retained for deferred processing, make an explicit typed snapshot instead of letting the varargs array escape.

### C. Merging `List<Integer>` and `List<Double>`

Do not assign directly to `List<Number>`. For read-oriented flows, use `List<? extends Number>`; for destinations receiving `Number`, use `List<? super Number>`. With multiple sources, you can define `appendNumbers(List<? super Number> sink, List<? extends Number> source)` and call it per source.

### D. Project has dozens of `@SuppressWarnings("unchecked")`

Inventory every usage, its data source, the invariant relying on a type token/schema, and the impact of failure. Replace raw casts with typed adapters or migrate generic arrays to collections where sensible. Where suppression remains necessary, scope it tightly and guard it with tests.

### E. Warning at call site even though the method is annotated

Do not fix this by annotating the caller. Inspect the method declaring the non-reifiable varargs parameter: is the body actually safe, or should a public API switch to a collection? A misplaced annotation can mask warnings in many places, causing heap pollution bugs to surface far away.

## 13. Common Mistakes

| Mistake | Why it is wrong | Better approach |
| --- | --- | --- |
| Using raw `List` across all layers | Loses type checking and causes unchecked conversions | Use `List<T>` or `List<?>` at proper boundaries |
| Casting `(List<String>) value` and trusting all elements are `String` | Type erasure does not verify elements | Validate each element and make a typed copy |
| Treating `List<Integer>` as `List<Number>` | Generics are invariant | Use appropriate bounded wildcards |
| Creating `new List<String>[n]` | Generic array creation is disallowed | Use collections or reifiable arrays |
| Letting a varargs array escape | Callers can cause heap pollution via an alias | Only read/copy; never retain or return the array |
| Adding `@SafeVarargs` to a method with unsafe writes | Annotation only hides warnings; does not alter runtime behavior | Fix the code and prove type safety |
| Suppressing `unchecked` at class level | Hides future new warnings | Suppress narrowly, document invariant, and test |
| Using `Class<List>` to "validate" `List<String>` | Only checks the outer `List` | Validate nested element types |
| Assuming `Collections.checkedList` fixes pre-existing elements | Wrapper view does not scan the backing list | Validate/copy incoming data |
| Patching the `ClassCastException` site with another cast | Source of heap pollution still remains | Trace back to the wrong-type write |
| Skipping `-Xlint` after refactoring | New warnings may appear at callers | Recompile with consistent flags |

## 14. Knowledge Self-Check

1. **Why cannot `List<Integer>` be assigned to `List<Number>`?** Because if allowed, a caller could insert a `Double` into an `Integer` list.
2. **How do `List<?>` and `List<Object>` differ?** `List<?>` expresses an unknown element type and accepts many `List<T>`; `List<Object>` only accepts the exact type argument `Object`.
3. **Why can `List<String>...` produce warnings?** Because varargs uses an array, while `List<String>` cannot fully verify its `String` type argument at runtime.
4. **What is the risk of `Object[] alias = lists; alias[0] = List.of(42)`?** It can store a `List<Integer>` into an array that the source assumes is `List<String>[]`, causing heap pollution.
5. **Does `@SafeVarargs` automatically check safety?** No; it is a promise by the method author and adds no runtime checks.
6. **When is `@SuppressWarnings("unchecked")` reasonable?** When there is solid evidence of the runtime type that the Java compiler cannot express, the suppression is narrowly scoped, and tests cover it.
7. **Does `Class.cast` validate an entire `List<String>`?** No; `String.class.cast` validates a single `String` element, while nested collections require level-by-level validation.
8. **What is the first reaction when seeing an unchecked warning?** Open the location, trace the source where type checking is lost, and fix the API contract; do not rush to hide the warning.

## 15. Current Official Documentation

- [Java SE 25 — `javac`, `-Xlint:unchecked`, `varargs`, `rawtypes` and `-Werror`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html).
- [Java SE 25 — `@SafeVarargs`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SafeVarargs.html).
- [Java Language Specification §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7).
- [Java Language Specification §9.6.4.7 — `@SafeVarargs`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.7).
- [Java SE 25 — `Class.cast`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#cast(java.lang.Object)).
- [Java SE 25 — `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).

**Completion criteria for an audit:** APIs express type relationships using proper generics/wildcards, varargs neither exposes nor corrupts arrays, data at untyped boundaries is genuinely validated, and warnings are eliminated **because the underlying risk has been resolved**.
