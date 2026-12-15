# Checking Annotation Applicability Rules by Language Level — `@SafeVarargs`

## 1. Context: the same annotation is not allowed in the same places across all Java versions

`@SafeVarargs` was introduced in **Java 7** to support methods or constructors with **varargs of non-reifiable element types**, typically generics such as `List<String>...` or `T...`. This annotation is a **promise by the library author** that the method/constructor body performs no operations that cause the varargs parameter to be used unsafely.

However, **the eligibility rules for placing `@SafeVarargs` depend on the Java language level**:

- **Java 7 and Java 8:** allowed on **constructors with varargs**, **`static` methods with varargs**, and **`final` methods with varargs**.
- **Java 9 onward:** in addition to the three cases above, allowed on **`private` instance methods with varargs**, even if not declared `final`.
- **All language levels considered:** forbidden on methods/constructors **without varargs**; forbidden on overridable instance methods such as ordinary non-`final` `public`/`protected` methods.

This is a **compile-time checking rule**, not a runtime feature toggled when the program executes. A piece of code may be valid when compiled with `javac --release 17` yet rejected with `javac --release 8`, even when using the exact same JDK to run the compiler.

The most important point of this lesson: **verify all three: (1) genuine varargs, (2) permitted annotation placement for the language level, and (3) actual safety**. Syntactic eligibility **does not** automatically prove that the varargs handling is safe.

### Learning objectives

After this lesson, you will:

1. Distinguish `T... items` (varargs) from `T[] items` or `List<T> items` (fixed-arity declarations).
2. Know exactly when `@SafeVarargs` is valid with constructors, `static`, `final`, and `private`.
3. Explain the change in **Java 9** and verify it with `javac --release 8` versus `javac --release 9`.
4. Distinguish **compile errors** from violating applicability rules, **unchecked warnings** from generic varargs, **redundant annotation warnings**, and **runtime errors** from heap pollution.
5. Understand how the warning-suppression scope of `@SafeVarargs` differs from `@SuppressWarnings("unchecked")`.
6. Review Java 17+ source code under current rules, without mixing old Java 7/8 restrictions into every project.

**Note on the module's Special Note:** Main examples use Java 17+ and current JLS/APIs. Java 7/8 rules are mentioned only to check **source-level compatibility** when reading code or configuring toolchains, not as fixed guidelines for new code.

## 2. What is `@SafeVarargs` and what does it affect?

The annotation type is declared in `java.lang`:

~~~java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.CONSTRUCTOR, ElementType.METHOD})
public @interface SafeVarargs {}
~~~

This is a **declaration description**, not a standalone Java file, and you do not need to copy this definition into a project. `SafeVarargs` is already built into Java; `@Target` indicates the annotation is for **constructors** or **methods**, not fields, classes, local variables, or individual parameters.

According to [Java SE 26 API — SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/SafeVarargs.html), the annotation makes a programmer assertion that the method/constructor does not use its varargs parameter in a potentially unsafe manner. It prevents the compiler from reporting certain **unchecked warnings** regarding declarations and calls of varargs with **non-reifiable** element types.

Generic method example:

~~~java
@SafeVarargs
public static <T> List<T> copy(T... values) {
    List<T> result = new ArrayList<>();
    Collections.addAll(result, values);
    return result;
}
~~~

This is a **method fragment**, not a standalone runnable program; appropriate `java.util.*` imports are needed. The method:

- Has `T... values`, making it a **variable-arity method**.
- Has modifier `static`, making it eligible for `@SafeVarargs` since Java 7.
- Only **reads** elements and copies them into a typed `T` collection; it does not use an `Object[]` alias to insert other types into the varargs array, nor does it directly return or store the varargs array reference for untrusted code to modify.
- Can be called as `copy("A", "B")`, with the compiler inferring `T = String`.

**Distinguishing "eligible to annotate" from "actually safe":** The compiler checks the **syntactic/placement conditions** described in the following sections; it does not prove that all internal logic is type-safe. `@SafeVarargs` does not replace review, tests, or invariant checks of the API.

## 3. Eligibility matrix by Java version

The table below is the core of this lesson. In each row, assume the last parameter is a valid varargs, such as `List<T>... groups`.

| Declaration kind | Java 7 | Java 8 | Java 9+ | Why |
| --- | --- | --- | --- | --- |
| Constructor with varargs | **Valid** | **Valid** | **Valid** | Constructors cannot be overridden |
| `static` method with varargs | **Valid** | **Valid** | **Valid** | Static methods are not polymorphically overridden |
| `final` instance method with varargs | **Valid** | **Valid** | **Valid** | Cannot be overridden |
| **Non-`final`** `private` instance method with varargs | **Invalid** | **Invalid** | **Valid** | Java 9 expanded the rule to private instance methods |
| Non-`final` `public`/`protected` instance method with varargs | **Invalid** | **Invalid** | **Invalid** | Can potentially be overridden |
| `abstract` method with varargs | **Invalid** | **Invalid** | **Invalid** | Does not belong to valid static/final/private categories |
| Interface `default` method with varargs | Default method syntax did not exist yet | **Invalid** if merely default, not private/static | **Invalid** if merely default | Default interface methods can be overridden |
| Interface `static` method with varargs | Static interface method syntax did not exist yet | **Valid** | **Valid** | Java 8+ permits static methods in interfaces |
| Declaration **without `...`** | **Invalid** | **Invalid** | **Invalid** | Not varargs |
| Using the annotation on a class, field, or local variable | **Invalid** | **Invalid** | **Invalid** | Not in `@Target({CONSTRUCTOR, METHOD})` |

Cases marked "syntax did not exist yet" reflect differences **in the language level itself**. Do not interpret the table as implying Java 8 interface syntax existed in Java 7.

### 3.1. Exact rule in current Java

According to [JLS Java SE 26 §9.6.4.7](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.4.7), the compiler must reject when:

1. A **fixed-arity method or constructor** has `@SafeVarargs`.
2. A **variable-arity instance method** has `@SafeVarargs` yet **is neither `static`, `final`, nor `private`**.

Constructors are a separate case: you do not need and cannot declare `static`/`final` on a constructor. The "static/final/private" check in the second condition applies to **methods**.

### 3.2. Why is there a "cannot be overridden" restriction?

`@SafeVarargs` has an effect beyond the method body, because it affects warnings at **method call sites**. If an instance method could still be overridden, a subclass could implement different, even unsafe logic. An annotation on a superclass method cannot guarantee the safety of every implementation reachable via dynamic dispatch.

- `static` methods undergo *hiding*, not instance-dispatch overriding.
- `final` methods cannot be overridden.
- `private` methods do not participate in overriding in that way.
- Constructors cannot be overridden.

Java 9 added `private` to the eligible conditions. This **does not mean** Java 7/8 already permitted `@SafeVarargs` on all private instance methods.

### 3.3. A trap: a `final` class does not substitute for a method's `final` modifier

Consider:

~~~java
public final class Example {
    @SafeVarargs
    public <T> void take(List<T>... values) { }
}
~~~

This is an **intentionally non-compiling snippet** (assuming `List` is imported). Even though the class is `final` so no subclass can override it, the JLS requires the **method itself** to have the `static`, `final`, or `private` modifier; the *class* being `final` does not satisfy that syntactic condition.

If the logic is safe and the annotation is needed, you can change the method to `public final <T> void take(...)`, or switch to `static`/`private` if the API design allows. Do not add modifiers solely to hide warnings while the method still contains unsafe operations.

## 4. Distinguishing true varargs from array and collection parameters

The first condition is that the declaration must genuinely be **variable arity**, recognized by the ellipsis `...` on the **last parameter**.

| Declaration | Is varargs? | Can use `@SafeVarargs` if method kind is valid? |
| --- | --- | --- |
| `static <T> void f(T... xs)` | **Yes** | **Yes**, if the body is safe |
| `static void f(List<String>... xs)` | **Yes** | **Yes**, if the body is safe |
| `static void f(String... xs)` | **Yes** | **Syntactically yes**, though it may emit a redundant-annotation warning |
| `static void f(String[] xs)` | **No** | **No**, even though the runtime parameter is an array |
| `static void f(List<String>[] xs)` | **No** | **No**, this is a fixed-arity array parameter |
| `static void f(List<String> xs)` | **No** | **No**, it is a collection |
| `static void f(int count, T... xs)` | **Yes** | **Yes**, because `T... xs` is last |
| `static void f(T... xs, int count)` | **Invalid** | Invalid varargs declaration itself because varargs is not last |

**Distinguishing type and syntax:** A varargs parameter is represented as an array at runtime, yet declaring `T[]` **does not turn it into varargs**. `@SafeVarargs` requires variable-arity syntax at the declaration, not merely an array-typed variable.

### 4.1. Compiler error example when omitting the ellipsis

File `InvalidFixedArity.java` — **intentionally does not compile**:

~~~java
import java.util.List;

public class InvalidFixedArity {
    @SafeVarargs
    public static void take(List<String> values) { }
}
~~~

~~~bash
javac --release 17 InvalidFixedArity.java
~~~

**Result:** Compile error, because `take(List<String>)` is a fixed-arity method. It is already `static`, yet **being static cannot compensate for missing varargs**. This result was verified using `javac` on JDK 24 in `--release 17` mode; exact error message wording may vary across other compilers.

### 4.2. Why not put `@SafeVarargs` everywhere for consistency?

`@SafeVarargs` is not a decorative annotation. It informs the compiler that the developer has checked type safety in handling a **non-reifiable varargs array**. Putting it on a non-varargs method causes an error; putting it on a method with `String...` may be valid yet suppresses no generic varargs warnings whatsoever.

If an API already accepts `Collection<T>` or `List<T>` and has no need for varargs, **do not convert it to `T...` just to be able to use the annotation**. Choose the API signature based on how callers use it and on type safety, not on suppressing diagnostics.

## 5. Why do generic varargs commonly emit `unchecked warning`?

Java uses **type erasure** for most generic type arguments. A type like `List<String>` is not fully reifiable at runtime, while varargs is implemented via an array. The interaction among arrays, erasure, and generic types requires the compiler to warn about **heap pollution** risks.

Declaration example:

~~~java
static void inspect(List<String>... groups) {
    System.out.println(groups.length);
}
~~~

This is an **illustrative method fragment** requiring `List` to be imported. When compiled with `-Xlint:unchecked`, the compiler typically warns that declaring varargs with element type `List<String>` may cause heap pollution. A call such as:

~~~java
inspect(List.of("a"));
~~~

may also cause a warning about creating a generic array for the varargs argument. `List.of` is a Java 9+ API; the illustrative snippet targets Java 17+, not Java 7 features.

**A method can behave logically safely and still generate warnings:** the compiler cannot always prove that the entire method body never mutates the array unsafely or lets an array alias escape. `@SafeVarargs` is the mechanism for the API author to make a **promise** after reviewing it.

### 5.1. What is reifiable?

Some types retain enough information at runtime to interact with arrays without corresponding generic varargs warnings, such as `String`, `Object`, and primitive types. Conversely, `List<String>` or an ordinary type variable `T` is **non-reifiable**.

Consequently:

~~~java
@SafeVarargs
static void log(String... values) {
    System.out.println(values.length);
}
~~~

is **syntactically valid**, yet the compiler is encouraged to warn about a **redundant SafeVarargs annotation**, because the `String` element is already reifiable. This is a **warning**, not a mandatory reason to reject the declaration. Indeed, with `javac --release 17 -Xlint:varargs`, the program above emits a redundant-annotation warning.

**Only use the annotation when there is a real generic varargs issue to address.** Cases where the element type is already safe need no annotation.

## 6. Complete Java 17+ example: constructor, static, final, and private

Create the file `SafeVarargsCasesDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class SafeVarargsCasesDemo {
    final int stored;

    @SafeVarargs
    public <T> SafeVarargsCasesDemo(List<? extends T>... groups) {
        int count = 0;
        for (List<? extends T> group : groups) {
            count += group.size();
        }
        stored = count;
    }

    @SafeVarargs
    public static <T> List<T> copy(T... items) {
        List<T> result = new ArrayList<>();
        Collections.addAll(result, items);
        return result;
    }

    @SafeVarargs
    public final <T> List<T> snapshot(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }

    @SafeVarargs
    private <T> int count(List<? extends T>... groups) {
        int result = 0;
        for (List<? extends T> group : groups) {
            result += group.size();
        }
        return result;
    }

    public int privateCount() {
        return count(List.of("one"), List.of("two", "three"));
    }

    public static void main(String[] args) {
        SafeVarargsCasesDemo demo = new SafeVarargsCasesDemo(
                List.of(1), List.of(2, 3));

        System.out.println("copy=" + copy("A", "B"));
        System.out.println("constructor=" + demo.stored);
        System.out.println("final=" +
                demo.snapshot(List.of("x"), List.of("y", "z")));
        System.out.println("private=" + demo.privateCount());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -Xlint:unchecked SafeVarargsCasesDemo.java
java SafeVarargsCasesDemo
~~~

Verified stdout:

~~~text
copy=[A, B]
constructor=3
final=[x, y, z]
private=3
~~~

Position-by-position analysis:

1. **Constructor `SafeVarargsCasesDemo(List<? extends T>... groups)`:** constructors with varargs are eligible to annotate. It only iterates over the groups and counts elements.
2. **`static` method `copy(T... items)`:** eligible since Java 7. It creates an `ArrayList<T>` and copies elements, neither writing into the varargs array nor letting the array escape to callers for mutation.
3. **`final` instance method `snapshot(...)`:** eligible since Java 7. It copies data into a new collection; the method cannot be overridden.
4. **`private` instance method `count(...)`:** eligible to annotate in Java 9+ even without writing `final`. It only reads list lengths.
5. `List.of(...)` is a Java **9+** API and the program is tested at `--release 17`. You cannot use this program verbatim to test Java 7/8 source compatibility.
6. The annotation does not make lists immutable; the safety of this example comes from **a body that neither corrupts the array nor casts erroneously**. This code uses new collections and valid read operations.

### 6.1. Writing code compatible with Java 7/8 source level

If you must publish a library for Java 7/8, use constructors, `static` methods, or `final` instance methods, and use only APIs supported by the target language/library level. For example, in Java 7:

~~~java
@SafeVarargs
public static <T> java.util.List<T> copy(T... values) {
    java.util.List<T> result = new java.util.ArrayList<T>();
    java.util.Collections.addAll(result, values);
    return result;
}
~~~

This is an **illustrative method**, not a standalone program. It demonstrates valid annotation placement since Java 7. In current Java code, you can use the diamond operator, `List.of`, and newer APIs if the project supports them; new code is not forced to use old syntax. What must be verified is **source compatibility**, not copying Java 7 style everywhere.

## 7. Direct comparison of `--release 8` and `--release 9` for a `private` method

This is the most important test to distinguish the two language levels. The same file can be compiled against two different release levels.

Create the file `PrivateEligibilityDemo.java`:

~~~java
import java.util.Arrays;
import java.util.List;

public class PrivateEligibilityDemo {
    @SafeVarargs
    private <T> int size(List<T>... groups) {
        int total = 0;
        for (List<T> group : groups) {
            total += group.size();
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(new PrivateEligibilityDemo()
                .size(Arrays.asList("a"), Arrays.asList("b", "c")));
    }
}
~~~

### 7.1. Compiling at Java 8 source level

~~~bash
javac --release 8 PrivateEligibilityDemo.java
~~~

**Result:** **Compile error**. In Java 8, a non-`final` `private` instance method does not belong to the cases permitted to bear `@SafeVarargs`. In testing with JDK 24, the compiler reported a message equivalent to "invalid SafeVarargs annotation; instance method is not final".

Separate warnings about obsolete release options (if emitted by the toolchain) **do not alter the primary reason for the compile error**. Diagnostic text and line numbers are not canonical stdout to compare character-by-character.

### 7.2. Compiling at Java 9 source level

~~~bash
javac --release 9 PrivateEligibilityDemo.java
java PrivateEligibilityDemo
~~~

Stdout:

~~~text
3
~~~

The exact same `private` method is now **valid**, because Java 9 expanded `@SafeVarargs` eligibility. `Arrays.asList` is an API suitable for this test on both Java 8 and Java 9, so **the difference lies in the annotation rules**, not in accidentally calling a new API.

**Important environment note:** `--release N` only works for releases **actually supported by the JDK performing the compilation**. Run `javac --help` to see which releases can be selected. If the current JDK has dropped support for compiling to an older release, use a separate appropriate JDK/toolchain to verify rather than omitting `--release` and assuming compatibility.

### 7.3. Purpose of `--release`

When choosing `--release 8`, `javac` applies the language and public API corresponding to release 8 (within the compiler's supported bounds), rather than merely setting the target classfile version. It helps detect syntax/API methods that only appeared in newer versions.

- `javac --release 8 ...`: tests pre-Java 9 annotation rules.
- `javac --release 9 ...`: verifies that private instance methods became permitted.
- `javac --release 17 ...`: suitable for learning examples and many Java 17+ projects.
- When publishing a library, target the **minimum Java version consumers actually need to support**, not just the version running on the developer's machine.

Do not confuse `--release` with a runtime checking mode. The compiler decides annotation validity **right when compiling source**.

## 8. Three scenarios the compiler must reject

### 8.1. Overridable instance method

Create `InvalidOverrideable.java` — **intentionally does not compile**:

~~~java
import java.util.List;

public class InvalidOverrideable {
    @SafeVarargs
    public <T> void take(List<T>... groups) { }
}
~~~

~~~bash
javac --release 17 InvalidOverrideable.java
~~~

Despite having varargs, `take` is neither `static`, `final`, nor `private`, so it is a compile error. Never assume every public varargs method can be annotated. If the API must allow overriding, **do not use `@SafeVarargs`** on that method. Consider changing the API signature to `Collection`/`List` to avoid generic varargs issues, or annotate only a valid, genuinely safe helper.

### 8.2. Fixed-arity method

The file `InvalidFixedArity.java` in Section 4 already illustrated `@SafeVarargs` on a method without `...`. It is rejected by the compiler at all release levels considered. Inspect the method signature itself, not merely its array type after erasure.

### 8.3. `final` class whose method lacks an eligible modifier

Create `InvalidFinalClassMethod.java` — **intentionally does not compile**:

~~~java
import java.util.List;

public final class InvalidFinalClassMethod {
    @SafeVarargs
    public <T> void take(List<T>... groups) { }
}
~~~

~~~bash
javac --release 17 InvalidFinalClassMethod.java
~~~

**Result:** Rejected by the compiler. The `final` modifier on the **class** does not replace the modifier required on the **method declaration**.

One fix if the API permits and the body is safe:

~~~java
@SafeVarargs
public final <T> void take(List<T>... groups) {
    for (List<T> group : groups) {
        System.out.println(group.size());
    }
}
~~~

This is a **method fragment inside a class**, not a standalone program. Adding `final` prevents overriding; only do so if it does not break the class's extension contract. Granted, if the class is already `final`, no subclass can override the method in practice, yet **the annotation rule still requires the modifier on the method itself**.

**Do not use `@SafeVarargs` on overridable `abstract` or `default` methods.** If generic varargs calls occur on an interface method, consider an API taking a collection or providing a safe static helper where truly needed.

## 9. Distinguishing syntax errors from warnings and runtime errors

There are three completely distinct classes of issues:

| Category | Example | What happens? | How to handle |
| --- | --- | --- | --- |
| **Compile error on annotation placement** | `@SafeVarargs public <T> void f(T... xs)` on a non-final method | No valid classfile is produced | Choose an eligible method/constructor kind; do not force the compiler to ignore it |
| **Compile error for non-varargs** | `@SafeVarargs static void f(String[] xs)` | No valid classfile is produced | Remove the annotation or design proper varargs if needed |
| **Unchecked warning from generic varargs** | Unannotated `static void f(List<String>... xs)` | Compiles, but emits warnings | Prove the body is safe then use `@SafeVarargs` on an eligible target, or change the API |
| **Redundant annotation warning** | `@SafeVarargs static void f(String... xs)` | Compiles; compiler may warn it is redundant | Remove the unnecessary annotation |
| **Runtime `ClassCastException`** | `@SafeVarargs` yet code uses an array alias to put `List<Integer>` into a `List<String>` slot | Compiles yet fails at runtime | Fix the design/logic; do not treat the annotation as proof of safety |

### 9.1. Program to observe unchecked warnings

Create `WarningsDemo.java`:

~~~java
import java.util.List;

public class WarningsDemo {
    static void unsafeDeclaration(List<String>... groups) {
        System.out.println(groups.length);
    }

    @SafeVarargs
    static void verified(List<String>... groups) {
        System.out.println(groups.length);
    }

    public static void main(String[] args) {
        unsafeDeclaration(List.of("a"));
        verified(List.of("b"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -Xlint:unchecked WarningsDemo.java
java WarningsDemo
~~~

Stdout of the **`java` command**:

~~~text
1
1
~~~

In testing, `javac -Xlint:unchecked` generated **two warnings** related to `unsafeDeclaration`: one at the non-reifiable varargs declaration, one at the call site. `verified` generated neither corresponding warning thanks to the annotation. Compiler messages appear on **`javac`'s diagnostic stream**, not the program's stdout.

The name `unsafeDeclaration` here means **not yet certified/annotated as safe**, whereas the sample body itself only reads the length and performs no error-causing operations. This is precisely why `@SafeVarargs` is useful on reviewed methods.

### 9.2. Annotation on a reifiable type: may just be a redundant warning

Create the file `RedundantMarkerDemo.java`:

~~~java
public class RedundantMarkerDemo {
    @SafeVarargs
    public static void log(String... words) {
        System.out.println(words.length);
    }

    public static void main(String[] args) {
        log("A", "B");
    }
}
~~~

~~~bash
javac --release 17 -Xlint:varargs RedundantMarkerDemo.java
java RedundantMarkerDemo
~~~

Stdout:

~~~text
2
~~~

The compiler may emit a redundant-annotation warning because `String` is a **reifiable element type**. The test JDK emitted that warning. **This is not a compile error** for missing static/final/private or varargs — both conditions were satisfied.

## 10. `@SafeVarargs` does not make unsafe code safe

The JLS and JavaDoc warn that a method **can satisfy annotation eligibility rules and still break type safety**. Because generic varargs is represented as an array, an `Object[]` alias can allow writing a list with the wrong type argument into a slot treated as `List<String>`.

Create `UnsafePromiseDemo.java` — **a runnable program that intentionally contains a design bug**:

~~~java
import java.util.List;

public class UnsafePromiseDemo {
    @SafeVarargs
    static void corrupt(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = List.of(42);
        String value = groups[0].get(0);
        System.out.println(value);
    }

    public static void main(String[] args) {
        try {
            corrupt(List.of("a"));
        } catch (ClassCastException ex) {
            System.out.println("caught=ClassCastException");
        }
    }
}
~~~

~~~bash
javac --release 17 UnsafePromiseDemo.java
java UnsafePromiseDemo
~~~

Stdout:

~~~text
caught=ClassCastException
~~~

**Why did this code still compile?**

1. The `corrupt` method has `List<String>...` and is `static`, so it is **valid in `@SafeVarargs` placement**.
2. Varargs is represented by an array. Assigning it to `Object[] alias` creates a reference to the same array.
3. `alias[0] = List.of(42)` puts a `List<Integer>` into an array that code trusts to hold `List<String>`. Due to erasure, Java cannot check the generic element at runtime during this write.
4. When retrieving `groups[0].get(0)` as a `String`, a runtime type check fails, causing `ClassCastException`.
5. The annotation **creates no new runtime checks** and does not make the logic safe. Worse, it suppresses warnings at call sites, making a false assertion even more dangerous.

This example is **intentionally unsuitable for production**; it is solely for understanding why you must review the method body before annotating. Do not use `@SuppressWarnings("unchecked")` or casts to "fix" this error; fix the operation that mutates the varargs array.

Source: [Java SE 26 API — SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/SafeVarargs.html), which includes a similar example of aliasing and heap pollution.

### 10.1. Checklist before promising safety

Before putting `@SafeVarargs` on a method:

- **Read the entire method body:** are new values assigned into varargs array elements? Is there an `Object[]`/raw type alias writing elements of the wrong generic type?
- **Check whether the array escapes:** is it returned directly, stored in a long-lived field, or passed to untrusted methods that could mutate the array?
- **Check every called method:** if passing the array to another helper, could the helper retain the reference or write invalid data?
- **Do not rely solely on `static`/`final`/`private`:** those modifiers only guarantee **non-overridability**, not that the body is type-safe.
- **Do not trust a single passing run:** heap pollution may only explode when a different element type is supplied or a rare branch executes.
- **Write tests with varied generic data:** test edge cases, aliasing, and unexpected element types.
- **If not confident:** prefer an API accepting `Collection<T>`/`List<T>` or a solution needing no non-reifiable varargs array.

## 11. `@SafeVarargs` versus `@SuppressWarnings("unchecked")`

These two annotations are **not equivalent**.

| Criterion | `@SafeVarargs` | `@SuppressWarnings("unchecked")` |
| --- | --- | --- |
| Purpose | Safety promise for **non-reifiable varargs** | Silences unchecked warnings within a code scope |
| Eligible targets | Only varargs constructors/methods with version-appropriate modifiers | Various declaration kinds per `@Target` |
| Call-site effect | **Can suppress warnings** for generic varargs array creation at callers | **Does not automatically suppress** warnings at call sites outside the annotated scope |
| Proves method body is safe? | **No**, the author must guarantee it | **No** |
| Prevents runtime `ClassCastException`? | **No** | **No** |
| Preferred usage | Carefully reviewed, non-overridable generic varargs methods | Local unchecked operation with clear rationale/proof, narrow scope |

Example:

~~~java
@SuppressWarnings("unchecked")
static void inspect(List<String>... groups) {
    System.out.println(groups.length);
}
~~~

This is an **illustrative method fragment**. The annotation can hide the declaration warning within the method's scope, but **must not be treated as a safety contract for all call sites**. Calls elsewhere can still warn about generic array creation.

Conversely, a varargs method verified safe with an eligible modifier should use `@SafeVarargs` as intended rather than broad warning suppression. If the compiler still warns about unsafe operations **inside the method** despite the annotation, inspect the logic instead of hastily stacking `@SuppressWarnings`.

**Do not use annotations as a substitute for a type-safe API.** For new APIs, if varargs calls bring no clear advantage, you can accept `Collection<T>`; this avoids creating an array of a non-reifiable type at call sites.

## 12. Checking by source level in projects

When modifying or reviewing code with `@SafeVarargs`, you need to know the **minimum Java version used to compile the source**, not just check `java -version` on your machine.

### 12.1. Minimal verification steps

~~~bash
javac -version
javac --help
javac --release 17 -Xlint:unchecked Example.java
~~~

These are **sample commands**, runnable only after creating the corresponding `Example.java` file. There is no fixed stdout for `javac --help` or compiler diagnostics; they depend on the JDK version.

Practical workflow:

1. **Read the build configuration:** check `--release`, Maven `maven.compiler.release`, or the Gradle Java toolchain and corresponding compiler arguments.
2. **Identify the minimum source/API release** required by the product/library.
3. **Check the signature:** does the last parameter have `...`? Is it generic/non-reifiable varargs?
4. **Check placement:** constructor, `static`, `final`, or `private` (`private` is only annotatable from Java 9).
5. **Run the compiler at the exact level:** do not assume a successful build on Java 17 implies Java 8 compatibility.
6. **Enable lint:** `-Xlint:unchecked` and, when useful, `-Xlint:varargs`, then distinguish declaration, invocation, redundant annotation, and unsafe-operation warnings.
7. **Read the method body and write tests:** compiler acceptance of the annotation does not prove the method has no heap pollution.
8. **Before changing modifiers:** check whether doing so breaks the library's valid API/overridability contract.
9. **Never hide compile-time errors:** if the compiler rejects `@SafeVarargs`, fix the signature or annotation placement; `@SuppressWarnings` does not make invalid syntax valid.

### 12.2. Java release differs from Java runtime

If you compiled classes with `--release 17`, running the application on a higher JVM version does not make the source code Java 8-compatible. Conversely, in a project with minimum release 8, a `private @SafeVarargs` helper is rejected **right at compile time**, even if CI runs on JDK 17 or 24.

Do not use "the annotation is retained at runtime" to infer source compatibility. `@SafeVarargs` has `RetentionPolicy.RUNTIME`, yet **its applicability restrictions are checked by the compiler at compile time**.

### 12.3. Maven and Gradle: points to watch

If the project uses Maven, check:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This is an **illustrative XML snippet** in `pom.xml`, not a complete file. Choose the release number per project. At level 8, a `private @SafeVarargs` method will be invalid at the language level.

With Gradle, you can configure the Java toolchain and/or `options.release` to match the target. **The toolchain selects the compiling JDK**; `--release` or the release setting determines which language/API is checked. Inspect the actual build configuration rather than confusing Gradle/Maven using a new JDK with permission to use every language feature of that JDK.

**If the compiler does not support `--release 8`:** use a JDK/toolchain capable of validating that release instead of skipping the check and claiming Java 8 support.

## 13. Special cases and edge limits

### 13.1. A `final` method in an inheritable class

A `final` instance method is still inherited under language rules (subject to other constraints), yet **cannot be overridden**. Thus `@SafeVarargs` on a `final` varargs method is valid; the method does not need to reside in a `final` class.

File `FinalMethodDemo.java`:

~~~java
import java.util.List;

public class FinalMethodDemo {
    @SafeVarargs
    public final <T> int sumSizes(List<T>... groups) {
        int sum = 0;
        for (List<T> group : groups) {
            sum += group.size();
        }
        return sum;
    }

    public static void main(String[] args) {
        FinalMethodDemo demo = new FinalMethodDemo();
        System.out.println(
                demo.sumSizes(List.of(3), List.of(4, 5)));
    }
}
~~~

~~~bash
javac --release 17 FinalMethodDemo.java
java FinalMethodDemo
~~~

Stdout:

~~~text
3
~~~

The example shows **the class does not need to be `final`**; the method just needs to be declared `final` with a body that handles varargs safely.

### 13.2. Constructors cannot be `static` or `final`

Do not place method modifiers on constructors just to legitimize `@SafeVarargs`. A constructor **with varargs** has been allowed to bear the annotation since Java 7. Whether the constructor uses generic type parameters or belongs to a generic class is not a requirement; the main condition remains that it is truly variable-arity and its body introduces no type-safety bugs if promised.

### 13.3. `private` methods in Java 9+ do not need `final`

Because private methods are not overridden under Java semantics, Java 9 added them to the eligible list. Deliberately adding `final` to every private helper just for assumed compatibility is usually unnecessary **if the minimum language level is Java 9+**.

However, if publishing a library supporting Java 8, a non-`final` private method **cannot** use the annotation at Java 8 source level. Changing the modifier may satisfy the compiler, yet you must still ensure the logic is genuinely safe.

### 13.4. Interface methods and overridability

Since Java 8, interfaces can have `static` methods; since Java 9, interfaces can have `private` methods. Such methods can qualify for `@SafeVarargs` if they are varargs and meet the other rules. By contrast, an ordinary interface **`default` method** can be overridden, so it cannot bear `@SafeVarargs` merely because it has a body.

Using modifier tricks to appease the compiler on public APIs is discouraged: if a method needs dynamic dispatch, preserve its extension contract and design a safe data-passing mechanism, such as a collection.

### 13.5. What happens when adding `@SafeVarargs` to an overridable method of a `final` class?

As `InvalidFinalClassMethod` verified, making the class `final` does not waive the modifier rule **on the method**. This is a pitfall to avoid when writing custom linters or reviewing code based on "the class cannot actually be subclassed."

### 13.6. What happens if a method still emits warnings despite being annotated?

The compiler is encouraged to warn when the body performs unsafe varargs operations, and may warn about redundant annotations on reifiable element types. Therefore:

- **Do not assert** that `@SafeVarargs` always makes a build completely warning-free.
- **Do not assert** that any warning means all annotation placements were syntactically invalid.
- **Do not assert** that no warnings proves runtime safety.
- Read the **specific diagnostic category** and cross-check against the JLS/Javadoc.

In particular, the compiler may fail to detect certain aliasing variants that cause heap pollution. Tests and code review remain essential requirements.

## 14. Applied scenarios

### 14.1. Maintaining a Java 8 library while CI runs on a newer JDK

You encounter:

~~~java
@SafeVarargs
private <T> void collect(List<T>... groups) {
    // Only reads the groups.
}
~~~

**Issue:** CI running JDK 17 does not mean `--release 8` allows it. If the project must release for Java 8, this declaration is invalid.

**Resolution:** Check the minimum Java release; if 8 is mandatory, use a `static` helper or appropriate `final` method (when it does not violate the API contract) and verify logical safety. If the project has genuinely moved its minimum to 17, `private @SafeVarargs` can be kept.

### 14.2. Public API meant to be overridable gets a generic varargs warning

You encounter:

~~~java
public <T> void accept(List<T>... groups) {
    // ...
}
~~~

You cannot attach `@SafeVarargs` directly to this overridable method. You can:

- Change to `public <T> void accept(List<T> groups)` if only a single list is actually needed.
- If multiple lists are needed, consider accepting `List<? extends List<? extends T>>` or a more suitable structure.
- If the API needs varargs for caller convenience, implement the processing inside a **valid `static`/`final`/`private` helper** audited as safe, though do not assume the helper automatically removes every warning on the still-overridable public method.

Do not mechanically alter signatures in a way that breaks source/binary compatibility without assessing impact on library consumers.

### 14.3. A `static` method has `String...` and is already annotated

This case is syntactically valid. Because `String` is a reifiable element type, the annotation is usually **redundant**. Removing `@SafeVarargs` clarifies the code's intent and avoids redundant warnings. Never change `String...` to `List<String>...` just to "justify" the annotation.

### 14.4. `@SafeVarargs` is present yet tests still fail with `ClassCastException`

Do not try to fix it by adding `@SuppressWarnings`. Check whether the method writes into an `Object[]` alias of the generic varargs array, returns/retains the array for external code to mutate, or passes it into an unsafe raw API. After fixing, test multiple data types and error paths.

## 15. Concise review checklist

When reviewing a declaration with `@SafeVarargs`, follow this order:

1. **Is the problem truly varargs?** The last parameter has `...`; the method/constructor is not just taking a normal array/collection.
2. **Which source level?** Read the build configuration, `--release`, and minimum Java version.
3. **Constructor or method?** Varargs constructors are permitted since Java 7; methods must be `static`/`final`, or `private` on Java 9+.
4. **Can the method be overridden?** If yes, the annotation is invalid.
5. **Is a `final` class being confused with a `final` method?** The compiler inspects the modifier on the method declaration.
6. **Is the generic element non-reifiable?** If it is only `String...`/`int...`, the annotation is usually unhelpful.
7. **Is the method body genuinely safe?** No heap pollution, no aliased array mutated with incompatible types.
8. **What kind of diagnostic is it?** Compile error, unchecked warning, redundant warning, or runtime error?
9. **Do warnings remain at callers?** `@SafeVarargs` and `@SuppressWarnings` have different scopes of effect.
10. **Tested building at the target release and running tests?** Do not substitute a developer machine's default build result for compatibility checks.
11. **Is there a clearer API option?** If varargs is unnecessary, consider a type-safe collection.
12. **Updated design documentation?** When using `@SafeVarargs` on a public API, the library author's commitment must be protected across future refactors.

## 16. Self-check questions

**Question 1.** Is `@SafeVarargs static <T> void f(T... xs)` valid since Java 7?  
**Answer:** Yes in terms of applicability rules, because it is a `static` varargs method. You must still verify the body is genuinely safe before using the annotation.

**Question 2.** Does `@SafeVarargs private <T> void f(List<T>... xs)` compile with `--release 8`?  
**Answer:** No, if the `private` method is not `final`. Java 9 added support for private instance methods.

**Question 3.** Is the same method valid with `--release 9`?  
**Answer:** Yes in annotation placement; logical safety must be verified separately.

**Question 4.** Is `@SafeVarargs public void f(List<String>... xs)` inside a `final` class valid?  
**Answer:** No, unless the method itself is `final`, `static`, or `private`. The compiler checks the method's modifiers.

**Question 5.** Does a generic constructor with varargs need a `final` modifier to use the annotation?  
**Answer:** No. Varargs constructors automatically qualify; constructors cannot be declared `final`.

**Question 6.** Is `@SafeVarargs static void f(List<String>[] values)` valid?  
**Answer:** No. The declaration uses `[]`, not `...`; this is a fixed-arity method.

**Question 7.** Is `@SafeVarargs static void f(String... xs)` a compile error?  
**Answer:** No. Usually just a redundant warning because `String` is reifiable and the annotation is unnecessary.

**Question 8.** Does `@SafeVarargs` guarantee `ClassCastException` can never happen?  
**Answer:** No. The `UnsafePromiseDemo` example still hits a runtime exception because the code causes heap pollution.

**Question 9.** Why does `@SuppressWarnings("unchecked")` not completely replace `@SafeVarargs`?  
**Answer:** It has local scope; it does not automatically suppress unchecked warnings from varargs array creation at other call sites. The two annotations have different meanings.

**Question 10.** Can you accept `List<List<String>>` instead of generic varargs when multi-argument syntax is unnecessary?  
**Answer:** Yes, if it fits the API and usage contract. A collection avoids creating a non-reifiable generic varargs array, though changing an existing API requires evaluating compatibility.

**Question 11.** When using JDK 24 to build code supporting Java 8, can you use private `@SafeVarargs` just because the JDK is new?  
**Answer:** No, if building with `--release 8`. Source-level rules remain those of Java 8.

**Question 12.** Since the annotation has `RetentionPolicy.RUNTIME`, does the compiler still check placement?  
**Answer:** Yes. Retention and compile-time eligibility rules are two independent matters.

## 17. Official sources

- [Java SE 26 JLS §9.6.4.7 — `@SafeVarargs`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.4.7): current rules on annotation placement, required varargs, call-site warning effects, and non-overridability.
- [Java SE 26 API — `SafeVarargs`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/SafeVarargs.html): `@Target`, compile-error conditions, redundant warnings, and aliasing example causing `ClassCastException` despite annotation.
- [Java SE 26 JLS §8.4.1 — Formal Parameters](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.4.1): varargs parameters, array types, and unchecked warnings when element types are non-reifiable.
- [Java SE 26 JLS §4.7 — Reifiable Types](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.7): distinguishing reifiable and non-reifiable types.
- [Java SE 26 JLS §4.12.2 — Heap Pollution](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.12.2): why varargs arrays with generics can lead to wrongly typed data.
- [JEP 213 — Milling Project Coin](https://openjdk.org/jeps/213): Java 9 enhancement allowing `@SafeVarargs` on private instance methods.
- [Oracle — Small Language Changes in Java SE 9](https://docs.oracle.com/en/java/javase/13/language/small-language-changes.html): confirms the Java 9 milestone and allowed method kinds. Historical release documentation is cited to confirm **when the change occurred**, not to replace the current JLS.
- [Java SE 7 JLS §9.6.3.7 — `@SafeVarargs`](https://docs.oracle.com/javase/specs/jls/se7/html/jls-9.html#jls-9.6.3.7): historical evidence of the initial Java 7 rule set; do not use the old edition in place of current Java rules.
- [Dev.java — Type Erasure and Generic Varargs](https://dev.java/learn/language/fp/generics/type-erasure/): illustrates heap pollution and why APIs must commit to safety when using generic varargs.

**Key takeaway:** `@SafeVarargs` is an **API author's safety promise**, not "magic" that makes generic varargs safe at runtime. Verify eligibility according to the **compiled language level**: has `...`, annotated on a constructor or `static`/`final` method; plus `private` starting in Java 9. Distinguish annotation-placement errors from unchecked warnings and real heap pollution errors, and keep the annotation only where safety has been proven.