# Java 7 — Safe Varargs: Declaration-Site and Call-Site Warnings

## Lesson objectives

When a Java method takes a parameter of type `T...`, we often call it concisely as `method(a, b, c)`. However, if `T` is a **non-reifiable** generic type, such as `List<String>`, the declaration `List<String>... groups` can produce **warnings at two different locations**:

1. **At the method declaration site:** the compiler warns that a varargs parameter with a non-reifiable generic element type may cause **heap pollution**.
2. **At the method call site:** the compiler warns when the call must create a varargs array whose generic element type cannot be fully verified at runtime.

The two warnings are related, but **they are not a single warning**. Understanding them helps you know when to fix an API design, when you can responsibly use `@SafeVarargs`, and why "zero warnings" is not proof that code is safe.

This lesson focuses on capabilities **still usable in modern Java**:

- Varargs mechanics, arrays created at call sites, type erasure, and reifiable types.
- Reading and reproducing `javac -Xlint:unchecked,varargs` warnings right at the declaration and invocation sites.
- Why heap pollution can lead to `ClassCastException` even when generic code looks properly typed.
- How to choose `@SafeVarargs` when you genuinely guarantee the implementation performs no unsafe operations.
- When the annotation is permitted: constructors, `static`, `final`, and `private` methods (added as eligible in Java 9).
- Limits of `@SuppressWarnings("unchecked")` and when to replace varargs with a collection.
- A testing matrix of compile warnings, runtime behavior, and examples that **must FAIL at compile time**.

All complete programs in this lesson can run on **JDK 17+**. Generic varargs syntax and `@SafeVarargs` were introduced in Java 7, yet the rules currently in force are the recommended scope of usage.

## 1. What is varargs actually?

A method whose last parameter is `T...` allows passing multiple arguments of type `T`:

```java
static int sum(int... numbers) {
    int result = 0;
    for (int n : numbers) {
        result += n;
    }
    return result;
}
```

This is an **illustrative method** to place inside a Java class. In the method body, `numbers` has array type `int[]`. The caller can write `sum(1, 2, 3)`; with a reifiable element type like `int`, there is no generic heap pollution issue discussed here.

A more complex situation:

```java
static int count(List<String>... groups) {
    int total = 0;
    for (List<String> group : groups) {
        total += group.size();
    }
    return total;
}
```

This is also an **illustrative method**, requiring `import java.util.List;`. The `groups` parameter is viewed inside the method as an array of `List<String>`, but Java generics use **type erasure**. At runtime, the array type cannot fully verify the `String` type argument of each `List`.

The `List<String>...` syntax is still **valid**. The compiler usually **warns**, rather than forbidding it outright. To see why, we need to distinguish *reifiable* and *non-reifiable* types.

### 1.1. Reifiable and non-reifiable

A **reifiable** type is a type whose information needed for type checking exists at runtime according to Java's rules. For example, `String`, `String[]`, `int`, raw `List`, and `List<?>` (unbounded wildcard) belong to suitable reifiable cases.

The `List<String>` type is **non-reifiable**: the `String` type argument is not retained for the runtime to verify the entire contents of a `List` instance. Likewise, `List<Integer>` and a type parameter `T` are not "turned into" complete runtime types merely by generic syntax.

For a varargs with non-reifiable elements:

```java
static void use(List<String>... lists) {
    // The compiler allows this, but may warn.
}
```

This is an **illustrative declaration fragment**. It is typed as a `List<String>[]` array within the source-level scope of the method body; the runtime cannot guarantee every array element holds a list of strings. This is an entry point where **heap pollution** can arise.

### 1.2. Why can arrays and generics conflict?

- Java arrays have **runtime component-type checks**, yet in an array of an erased generic type, the runtime component type cannot know the full type argument.
- Java arrays are **covariant**: for example, `String[]` can be viewed through `Object[]`, and invalid assignments are checked at runtime.
- Generics are generally **invariant**: `List<String>` cannot be directly assigned to `List<Object>` just because `String` extends `Object`.
- When varargs creates an array for a non-reifiable element type, code can create an alias path via `Object[]` to put a value of a different generic type into the array.
- The compiler cannot strictly verify all types inside collections at runtime. Mistakes may surface only when code retrieves an element and needs to convert it to `String`, causing `ClassCastException`.

**Interim conclusion:** `List<String>...` does not by itself mean "immediately broken." It creates a **risk point**. A method that only reads lists and does not leak or unsafely mutate the array can be correct; a method that stores, writes, or passes the array to other code can be dangerous.

## 2. Two warning locations: diagram of the compiler's path

Consider a method without `@SafeVarargs`:

```java
static int count(List<String>... groups) {
    int total = 0;
    for (List<String> group : groups) {
        total += group.size();
    }
    return total;
}
```

And a call with individual arguments:

```java
int n = count(List.of("A", "B"), List.of("C"));
```

Both snippets reside in a class context with `import java.util.List`. The declaration states a **signature capable of causing heap pollution**. At the invocation, the compiler must **pack the arguments into a varargs array** of a non-reifiable type. Thus, the same feature can produce **two warnings at two different source locations**.

```text
DECLARATION SITE
    static int count(List<String>... groups)
                         |
                         +-- non-reifiable varargs element type
                         +-- may report "Possible heap pollution ..."
                         |
                         v
CALL SITE
    count(List.of("A", "B"), List.of("C"))
           |
           +-- variable-arity call
           +-- compiler creates the corresponding varargs array
           +-- may report "unchecked generic array creation ..."
                         |
                         v
METHOD BODY
    groups is an array;
    whether the code is safe depends on how the array is handled.
```

**Do not infer:** "the method only reads, so the compiler certainly won't warn." The compiler typically warns immediately because **the varargs type is non-reifiable**; it does not run a full semantic proof over the method body before flagging potential hazards.

**Also do not infer:** every varargs call produces a warning. Warnings depend on the element type, whether `@SafeVarargs` is properly used, the call form, and compiler flags. To verify specifically, use `-Xlint:unchecked,varargs` and inspect the compiler's actual locations.

### 2.1. Short distinction table

| Aspect | Declaration site | Call site |
| --- | --- | --- |
| Source example | `static void f(List<String>... a)` | `f(List.of("A"), List.of("B"))` |
| Main cause | Varargs parameter has a non-reifiable element type | Creating a varargs array for a non-reifiable element type at the call |
| Common warning | `Possible heap pollution from parameterized vararg type ...` | `unchecked generic array creation for varargs parameter ...` |
| Who is usually responsible for resolving it? | **API author**: prove the method body is safe or change the design | **Call-site author**: check whether the API is safe, choose a suitable call/API |
| Annotation designed for safe cases | `@SafeVarargs` placed on an eligible method/constructor | Callers benefit because a valid `@SafeVarargs` declaration can eliminate the call-site warning |
| How to check | `javac -Xlint:unchecked,varargs` on the declaration file | Same command on the file containing the call |
| What must not be done | Silence the warning with the annotation if the method body still causes heap pollution | Treat absence of warnings as a guarantee of runtime type safety |

## 3. Experiment A — Reproducing warnings precisely at both sites

Save as `DeclarationCallWarningsDemo.java`:

```java
import java.util.List;

public final class DeclarationCallWarningsDemo {
    static int count(List<String>... groups) {
        int total = 0;
        for (List<String> group : groups) {
            total += group.size();
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println("total=" + count(List.of("A", "B"), List.of("C")));
    }
}
```

Compile with warnings enabled:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 DeclarationCallWarningsDemo.java
java DeclarationCallWarningsDemo
```

On the verification JDK, compilation produces **two warnings**, essentially matching:

```text
DeclarationCallWarningsDemo.java:4:
warning: [unchecked] Possible heap pollution from parameterized vararg type List<String>

DeclarationCallWarningsDemo.java:13:
warning: [unchecked] unchecked generic array creation for varargs parameter of type List<String>[]

2 warnings
```

The output above **omits column carets, echoed source lines, and PowerShell-specific formatting** to focus on the two key diagnostics. Exact phrasing, line wrapping, and line numbers may vary across JDKs/terminal layouts. The goal of the test is to observe **one warning at the declaration and one at the call site** when using `-Xlint:unchecked,varargs`.

**Stdout when running the program:**

```text
total=3
```

### 3.1. Analyzing the first warning

The line:

```java
static int count(List<String>... groups)
```

is the declaration site with a non-reifiable generic element type. The compiler warns about potential heap pollution from using this kind of varargs. **The signature carries potential risk**, even though the sample body only counts elements and performs no writes to the array.

This does not mean the JDK determined a bug has definitely happened. It is a **static warning about the potential for an issue**. The API author needs to analyze whether the array is mutated, aliased, escaped, or passed to code that could alter it.

### 3.2. Analyzing the second warning

The line:

```java
count(List.of("A", "B"), List.of("C"))
```

is the call site with two separate `List<String>` values. A variable-arity call may need to create an array to pass the lists into the varargs parameter. Because the element is non-reifiable `List<String>`, the compiler reports *unchecked generic array creation*. This warning addresses **the API user at the call site**, not necessarily because the danger lies inside the caller itself.

If the method lives in a library and the caller is in another file, the call-site warning may be the first thing library users see. Therefore, properly resolving the declaration on the library side improves the experience for many callers.

### 3.3. Why did the program still output 3?

The code counts list sizes without assigning the wrong kind of list into the array or leaking the array. For the inputs in the example, behavior is valid and `total=3`. However, **a single valid run does not erase the general risk of the signature**. See the heap pollution counterexample below to see what can go wrong.

## 4. Actual heap pollution: the warning exists for a reason

**Heap pollution** is when a variable with a parameterized type points to an object that does not conform to that type. With generic varargs, one deliberate way to create this error is to view the array as `Object[]` and place a `List<Integer>` into a slot the compiler trusts to be `List<String>`.

### Counterexample program: `HeapPollutionDemo.java`

```java
import java.util.List;

public final class HeapPollutionDemo {
    static String first(List<String>... groups) {
        Object[] asObjects = groups;
        asObjects[0] = List.of(42);
        return groups[0].get(0);
    }

    public static void main(String[] args) {
        try {
            System.out.println("value=" + first(List.of("A")));
        } catch (ClassCastException e) {
            System.out.println("caught=" + e.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 HeapPollutionDemo.java
java HeapPollutionDemo
```

The compiler warns at both the **declaration** and the **call site**, just like Experiment A; the program still compiles. Stdout:

```text
caught=ClassCastException
```

### 4.1. Error path

1. The caller creates a list holding `String` and passes it to `first`.
2. Inside `first`, the varargs array is given an alias `Object[] asObjects`. This is permitted due to Java's array type relationships.
3. `asObjects[0] = List.of(42)` puts a **`List<Integer>`** into an array that source code treats as `List<String>[]`.
4. At runtime, the array has an erased component type, i.e., `List[]`. The array's runtime check does not distinguish `List<Integer>` from `List<String>`, so this assignment is not blocked by type argument.
5. `groups[0].get(0)` returns an `Integer` while the compiler relies on the generic type `List<String>` and expects `String`. The implicit cast when using the result leads to `ClassCastException`.
6. `main` catches the exception only to keep the output deterministic. In a real application this is a type-safety bug, not an error to swallow.

**Do not run this example with real data.** It intentionally creates unsafe behavior to demonstrate a path that the warnings are meant to help you spot.

### 4.2. Why is ArrayStoreException not thrown immediately?

If you had a real `String[]`, attempting to store an `Integer` into it via `Object[]` would be blocked by the runtime array store check. However, the array in the counterexample holds runtime elements of type `List`, and both `List<String>` and `List<Integer>` have `List` instances after erasure. The runtime does not know the required type argument is `String`, so storing `List.of(42)` is not blocked at assignment time; the error appears later when reading it out as `String`.

Learning point: **type erasure does not eliminate array type checking**, but it makes the runtime check too coarse to guarantee the inner generic parameter.

## 5. Safe varargs: conditions for `@SafeVarargs` to be a justified commitment

Java provides the `@SafeVarargs` annotation so the author of a varargs method or constructor can commit that the implementation **performs no operations that could cause unsafe behavior on the non-reifiable varargs parameter**.

When valid, the annotation helps reduce related warnings:

- The warning about possible heap pollution at the declaration.
- The unchecked generic array creation warning at variable-arity call sites.
- However, it **does not enforce a full type-safety proof**. If the author applies the label wrongly, the program can still fail at runtime.
- With `-Xlint:varargs`, `javac` may still warn about dangerous operations **inside** a method annotated with `@SafeVarargs`, such as passing an array alias somewhere that could cause heap pollution.

### 5.1. Conditions for evaluating the method body

Before adding `@SafeVarargs`, verify:

1. **Do not store wrongly typed values into the varargs array.** Do not use an `Object[]` alias to place a list with a different generic type inside.
2. **Do not let the varargs array escape** in a state where other code could mutate it contrary to contract. For instance, storing it in a shared field or returning the raw array with a type/alias that could lead to unsafe writes.
3. **Do not pass the array to an unsafe helper** or an API that might retain and mutate it outside your control.
4. **Do not mix generic types via unchecked casts/raw types.** Casts added solely to silence compiler errors are an audit red flag.
5. **Process elements strictly per generic constraints** and avoid modifying the array. Reading elements and copying into a new collection is usually easier to prove safe.
6. **Do not extend the promise beyond what was tested/audited.** If the implementation changes later, re-evaluate the annotation.

A `@SafeVarargs` method can call helpers or use reflection, so the audit must trace the **entire data path**, not just check whether a direct assignment `groups[0] = ...` is present.

## 6. Experiment B — A safely annotated `@SafeVarargs` method

Goal: accept multiple lists, copy elements from each list into a new `ArrayList`, **without modifying or exposing the varargs array**. The method returns a new list of type `T`; the result is mutable because the implementation chooses `ArrayList`.

### File `SafeJoinDemo.java`

```java
import java.util.ArrayList;
import java.util.List;

public final class SafeJoinDemo {
    @SafeVarargs
    public static <T> List<T> join(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }

    public static void main(String[] args) {
        List<String> joined = join(List.of("A", "B"), List.of("C"));
        System.out.println("joined=" + joined);
        System.out.println("size=" + joined.size());
    }
}
```

Compile and run:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 SafeJoinDemo.java
java SafeJoinDemo
```

When verifying the sample code with `-Xlint:unchecked,varargs`, the compiler **emits no diagnostics**. Stdout:

```text
joined=[A, B, C]
size=3
```

### 6.1. Why marking it safe is justified

- `join` is a `static` method, belonging to the category allowed to bear `@SafeVarargs`.
- `groups` is a varargs array with a non-reifiable generic element type, but the method body only **iterates and reads** groups of compatible types.
- Each `List<? extends T>` has its elements copied via `addAll` into the result list.
- There is no `Object[]` alias, no writing mismatched elements into `groups`, and no returning or storing `groups` for external code.
- Callers receive a new `List<T>`, not a reference to the **varargs array**. When a source list changes after the call, the result list is a separate list (note: inner element objects may still be the same references; this is not a deep copy).
- The warning disappearance results from a valid annotation on audited code; **the reason for safety comes from the implementation**, not from the annotation alone.

### 6.2. Copying a collection does not mean deep copy

If `T` is a mutable object, `result.addAll(group)` copies **element references**, without cloning each object. The goal of the annotation here is to avoid heap pollution from generic varargs; it does not promise immutability, thread safety, or deep copying.

### 6.3. Do not alter signatures just to apply the annotation

If an API does not need varargs or cannot be proven safe, consider designing the API around `Collection` or `List`, avoiding some of the risks of generic arrays. Do not slap `@SafeVarargs` onto any method merely to make the entire build warning-free.

## 7. Experiment C — Reifiable type with an unbounded wildcard

Another solution without using the annotation is to **change the accepted type** if the API contract truly permits it. For example, if you only need to count elements without reading them as `String`, `List<?>...` may fit.

### File `ReifiableWildcardDemo.java`

```java
import java.util.List;

public final class ReifiableWildcardDemo {
    static int count(List<?>... groups) {
        int total = 0;
        for (List<?> group : groups) {
            total += group.size();
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println("count=" + count(List.of("A", "B"), List.of(42)));
    }
}
```

Run:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 ReifiableWildcardDemo.java
java ReifiableWildcardDemo
```

The compiler **emits no generic varargs warning** in this test. Stdout:

```text
count=3
```

### 7.1. Why is this valid?

`List<?>` (unbounded wildcard) is a reifiable case under Java's type rules, so the varargs element type `List<?>` avoids the non-reifiable issue of `List<String>`. The `count` method also needs no knowledge of the lists' generic arguments; it only calls `size()`.

However, this is **not** an equivalent replacement for every API. If the original contract requires `List<String>` to read/write strings, changing to `List<?>` **widens the set of allowed arguments** and reduces the type information the method can use. The example above intentionally allows a `List<Integer>` under the new contract. Therefore:

- **Only use `List<?>...` when you genuinely do not need a specific element type.**
- Do not change the type to a wildcard solely to make warnings vanish while silently changing the contract.
- For an API needing a consistent type `T` across groups and returning `List<T>`, `@SafeVarargs` on an audited implementation like `SafeJoinDemo` is usually clearer.

## 8. `@SafeVarargs` is not a protective talisman

An important issue: Java validates the annotation's **placement**, yet the compiler cannot guarantee the implementation is completely safe along all paths. You can put `@SafeVarargs` on a `static` method and then write a body that deliberately causes heap pollution.

### Intentionally dangerous file: `UnsafeAnnotatedDemo.java`

```java
import java.util.List;

public final class UnsafeAnnotatedDemo {
    @SafeVarargs
    static String first(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = List.of(42);
        return groups[0].get(0);
    }

    public static void main(String[] args) {
        try {
            System.out.println("value=" + first(List.of("A")));
        } catch (ClassCastException e) {
            System.out.println("caught=" + e.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 UnsafeAnnotatedDemo.java
java UnsafeAnnotatedDemo
```

In testing, the compiler emits **one warning from `-Xlint:varargs` inside the method body** where the array is used:

```text
warning: [varargs] Varargs method could cause heap pollution
from non-reifiable varargs parameter groups
1 warning
```

The `[unchecked]` warnings at the declaration and call site were suppressed by the annotation, **yet runtime still fails**. Stdout:

```text
caught=ClassCastException
```

### 8.1. Lessons from this result

- The annotation expresses **the author's promise**, not runtime validation for generic type arguments.
- `javac -Xlint:varargs` can detect certain suspicious operations even with `@SafeVarargs` present, but is not guaranteed to catch every type-safety hole across helpers, reflection, or complex code.
- **Do not use `@SafeVarargs` to legitimize code that has dangerous warnings.**
- If you see a `[varargs]` warning inside an annotated method body, audit the varargs variable, aliases, storage sites, and where it is passed.
- If heap pollution exists, **fix the algorithm or API**, rather than merely moving suppressions around.

This snippet is intentionally unsafe for educational purposes only. Do not use it as a production implementation.

## 9. Where `@SafeVarargs` is permitted

This annotation is only permitted on **varargs methods/constructors** whose form satisfies Java's rules. The idea is to prevent safety promises from being broken by an overriding implementation in a subtype.

For Java 17+:

| Declaration kind | Can `@SafeVarargs` be used? | Notes |
| --- | --- | --- |
| Constructor with varargs | Yes | Constructors cannot be overridden |
| `static` method with varargs | Yes | Not overridden via instance dispatch |
| `final` instance method with varargs | Yes | Cannot be overridden |
| `private` instance method with varargs | Yes (Java 9+) | Private methods are not overridden under standard contracts |
| `public`/`protected`/package-private instance method, **non-final** and overridable | No | Compiler rejects the annotation because an override could break the promise |
| Non-varargs method | No | `@SafeVarargs` applies only to varargs declarations |
| A statement at a call site | No | The annotation applies at the declaration, not directly on a call |

**Version note:** Support for `@SafeVarargs` on **private instance methods** was added in Java 9. On JDK 17+, this is a valid, actively supported usage; there is no need to tie the lesson to old tooling.

### 9.1. Java 9+ illustrative program: `PrivateSafeDemo.java`

```java
import java.util.List;

public final class PrivateSafeDemo {
    @SafeVarargs
    private <T> int count(List<? extends T>... groups) {
        int result = 0;
        for (List<? extends T> group : groups) {
            result += group.size();
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println("privateTotal=" + new PrivateSafeDemo()
                .count(List.of(1, 2), List.of(3)));
    }
}
```

Run:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 PrivateSafeDemo.java
java PrivateSafeDemo
```

In testing, the compiler emits no diagnostics; stdout:

```text
privateTotal=3
```

The `count` method is **private**, has varargs, and does not alias/store/write the array, so the commitment is justified. This demo specifically shows **there is no need for `final` on a private instance method** just to use `@SafeVarargs` from Java 9 onward.

### 9.2. Case the compiler must reject: overridable instance method

File `InvalidInstanceAnnotation.java`:

```java
public class InvalidInstanceAnnotation {
    @SafeVarargs
    public <T> void print(T... values) {
        System.out.println(values.length);
    }
}
```

Compile:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 InvalidInstanceAnnotation.java
```

**Expected: FAIL** because the `public` method is an overridable instance method, neither `final` nor `private`. The error lies in the **annotation placement requirement**, not an assertion that the body of `print` itself causes heap pollution. If the API design needs overriding, do not break class extensibility with `final` just to silence a warning; consider the signature or handle warnings appropriately.

### 9.3. Case the compiler must reject: non-varargs method

File `InvalidNonVarargsAnnotation.java`:

```java
import java.util.List;

public final class InvalidNonVarargsAnnotation {
    @SafeVarargs
    private static void print(List<String> values) {
        System.out.println(values);
    }
}
```

Command:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 InvalidNonVarargsAnnotation.java
```

**Expected: FAIL** because the parameter is `List<String> values`, not varargs `List<String>... values`. The annotation is not a way to mark "generics in general" as safe; it targets varargs issues.

## 10. Why not create a generic array directly?

When learning varargs, learners often want to write:

```java
List<String>[] lists = new List<String>[2];
```

This is an **intentionally invalid snippet**: Java does not permit directly creating an array with such a non-reifiable parameterized element type. The same fundamental reason involves **type erasure and runtime array store checks**: runtime lacks sufficient information to enforce `List<String>` on every element.

### Compile-negative file: `InvalidGenericArray.java`

```java
import java.util.List;

public final class InvalidGenericArray {
    static void run() {
        List<String>[] lists = new List<String>[2]; // INTENTIONALLY INVALID
        System.out.println(lists.length);
    }
}
```

Command:

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 InvalidGenericArray.java
```

**Expected: FAIL** with an error equivalent to `generic array creation`.

Interestingly, generic varargs syntax is still permitted, with control via warnings and `@SafeVarargs` when proven safe. This does not mean you can replace a forbidden array creation with an unchecked cast and treat it as safe. Unchecked operations must be examined at the actual source of risk.

## 11. Can `@SuppressWarnings("unchecked")` replace `@SafeVarargs`?

**Do not treat the two annotations as equivalent.**

- `@SuppressWarnings("unchecked")` is a general suppression mechanism for `unchecked` warnings within a given source scope. It is **not** a specialized promise of a varargs API and usually does not provide the same warning reduction in **other caller files**.
- `@SafeVarargs` is designed specifically for safe varargs declarations, eliminating generic varargs warnings at both declarations and invocations when language conditions allow.
- `@SuppressWarnings` does not alter type erasure, does not cure heap pollution, and does not guarantee code is free of `ClassCastException`.
- If a local line requires an unchecked cast with a clear proof, use suppression with the **narrowest possible scope** along with an explanatory comment and tests. Do not slap it on an entire class/package to hide unrelated warnings.
- For an eligible generic varargs method that can be proven safe, choosing `@SafeVarargs` properly is a much better message for callers.

### 11.1. Do not confuse three kinds of evidence

| What you observe | What does it tell you? | What does it **not** prove? |
| --- | --- | --- |
| No warnings when `javac` uses default flags | The compiler did not display warnings in that configuration | That the code is definitely safe |
| No warnings with `-Xlint:unchecked,varargs` enabled | No warnings in those categories for this build path | That every runtime branch/helper is type-safe |
| `@SafeVarargs` compiles cleanly | Annotation placement is syntactically and structurally valid | That the method body was comprehensively verified semantically |
| Test output is right for one input set | That input set did not expose a bug | That no heap pollution exists for other inputs |
| `[varargs]` warning inside an annotated method | Compiler spotted a suspicious operation needing audit | That the compiler found every failing path |

**The goal is safe code and clear contracts**, not merely reducing warning line counts in the terminal.

## 12. Choosing an alternative API when generic varargs are unnecessary

If an API does not truly need multi-argument syntax, it can accept a collection containing the groups:

```java
static int countGroups(List<? extends List<String>> groups) {
    int total = 0;
    for (List<String> group : groups) {
        total += group.size();
    }
    return total;
}
```

This is an **illustrative method**, requiring `import java.util.List`. A call might look like `countGroups(List.of(List.of("A", "B"), List.of("C")))`. This design avoids a non-reifiable varargs array in the method signature. On the flip side, callers must construct/pass an outer collection, and the API does not support calling `count(a, b, c)` as before.

You can choose among these directions:

1. **Keep varargs, audit, and apply `@SafeVarargs`** when an ergonomic API is needed and the implementation is justified safe.
2. **Use `List<?>...`** when no specific element-type constraint is needed at all (noting the contract change).
3. **Use a collection parameter** when group count/lifetime/typing should be explicit and varargs adds little value.
4. **Use non-varargs overloads** for a few genuinely fixed cases if you want to keep a strict contract.
5. **Fix dangerous data or helpers** rather than clinging to the current API if type safety cannot be guaranteed.

### 12.1. Do not choose raw types as an escape hatch

```java
// Not recommended to avoid generic varargs warnings.
static void process(List... groups) {
    // Loses parameterized type information in the API.
}
```

This code is illustrative, not a solution to use. Raw `List` weakens type checking and can push unchecked warnings elsewhere. Eliminating one warning does not equal a safe design.

### 12.2. Do not overuse `Object...`

`Object...` is varargs with reifiable elements, but switching `List<String>...` to `Object...` to squash warnings destroys the contract: callers can pass inappropriate data types and the code must check/cast manually. Choose it only if the API is genuinely designed to accept heterogeneous values, not as a suppression trick.

## 13. Verification workflow in codebases and CI

When encountering a generic varargs warning, inspect in the following order.

### 13.1. Step 1 — Enable clear diagnostics

```bash
javac --release 17 -Xlint:unchecked,varargs -encoding UTF-8 DeclarationCallWarningsDemo.java
```

In projects using Maven/Gradle, configure the corresponding compiler task to pass the lint options. You do not need to alter the project structure just to run a test; you can create a standalone Java file in a sandbox environment to verify.

If CI requires a warning-free build, consider `-Werror` **only after evaluating warning severity and remediation strategy**, rather than enabling it and hastily slapping suppressions everywhere. Warnings are signals requiring triage.

### 13.2. Step 2 — Pinpoint the exact location

- Warning at signature: inspect `List<T>...`, `T...`, or the non-reifiable parameterized type at the declaration.
- Warning at call: identify which calls construct the generic varargs array.
- `[varargs]` warning inside an annotated method: inspect aliases, passing the array to helpers, field storage, and escapes.
- Do not conflate generic varargs warnings with `unchecked` cast/`rawtypes` warnings from unrelated code.

### 13.3. Step 3 — Decide who fixes it

**API authors** should prefer fixing at the root: fix unsafe bodies, change signatures if necessary, audit annotations. **Callers** should verify the method is truly safe or pick an alternative API when the library cannot be modified. Placing `@SuppressWarnings` on every caller usually hides the problem without addressing design-level risk.

### 13.4. Step 4 — Positive and negative tests

- **Positive compile:** `SafeJoinDemo`, `ReifiableWildcardDemo`, `PrivateSafeDemo` compile cleanly with lint.
- **Positive runtime:** `SafeJoinDemo` returns a list of the expected type/contents; `DeclarationCallWarningsDemo` outputs `total=3` yet emits two warnings.
- **Negative runtime:** `HeapPollutionDemo` and `UnsafeAnnotatedDemo` intentionally produce `ClassCastException` to demonstrate why warnings and annotations must be understood properly.
- **Negative compile:** invalid annotations and generic array creation are rejected by the compiler.
- **Regression:** if someone modifies an implementation already marked `@SafeVarargs`, repeat the heap-pollution path audit and tests.

### 13.5. Step 5 — PR review

For changes adding `@SafeVarargs`, reviewers should ask:

1. Is the varargs element type non-reifiable? Which warnings were resolved?
2. Does the method/constructor belong to an annotatable category?
3. Does the method write to `groups`, use an `Object[]` alias, store to a field, or return the array externally?
4. Could any helper/reflection/unchecked cast mutate the array or violate generic constraints?
5. Is there shared mutable/concurrent data that invalidates safety assumptions?
6. Do tests distinguish "no warnings" from "impossible to have heap pollution"?
7. Is the annotation documented with the safety rationale, not merely "to suppress warning"?

If new code changes how callers use the API, evaluate API compatibility and test key callers rather than reviewing only one library file.

## 14. Summary of the six programs and expected warnings

The illustrative test suite was compiled with `javac --release 17 -Xlint:unchecked,varargs`. Expected results:

| Program | Compiler warnings | Stdout | Lesson |
| --- | --- | --- | --- |
| `DeclarationCallWarningsDemo` | 2 `[unchecked]`: declaration + call site | `total=3` | Two distinct warning locations |
| `SafeJoinDemo` | None | `joined=[A, B, C]` and `size=3` | Annotation paired with a safe implementation |
| `ReifiableWildcardDemo` | None | `count=3` | Unbounded wildcard is reifiable; wider contract |
| `HeapPollutionDemo` | 2 `[unchecked]` | `caught=ClassCastException` | Heap pollution can actually occur |
| `PrivateSafeDemo` | None | `privateTotal=3` | Private instance methods are annotatable on Java 9+ |
| `UnsafeAnnotatedDemo` | 1 `[varargs]` inside body | `caught=ClassCastException` | Dishonest annotation does not remove runtime risk |

Three compile-negative files:

| File | Expected | Cause |
| --- | --- | --- |
| `InvalidInstanceAnnotation.java` | FAIL | `@SafeVarargs` on an overridable instance method |
| `InvalidNonVarargsAnnotation.java` | FAIL | `@SafeVarargs` on a non-varargs method |
| `InvalidGenericArray.java` | FAIL | Invalid `new List<String>[2]` array creation |

**Note on warning counts:** Counts in the table apply to the exact source code and lint options shown. Compiler configuration, JDK, helpers, or terminal formatting can change wording/diagnostic format. To verify, read **the source line location, the `[unchecked]`/`[varargs]` category, and the reason** rather than matching a log line verbatim.

## 15. Common misunderstandings

### 15.1. "A warning means the method definitely corrupts data"

Incorrect. `DeclarationCallWarningsDemo` emits warnings and runs cleanly on the sample input. The compiler warns about **potential** heap pollution from combining arrays and non-reifiable generics; it does not prove the current method has already written bad data. What is needed is auditing the implementation.

### 15.2. "Warnings only appear at the declaration site"

Incorrect. For a variable-arity call requiring generic varargs array creation, the compiler can warn **at the call site**; library users can see warnings even without owning the method's source.

### 15.3. "`@SafeVarargs` is proof that code is safe"

Incorrect. `UnsafeAnnotatedDemo` has `@SafeVarargs` in a valid placement, yet still creates heap pollution and `ClassCastException`. The annotation is a commitment from the author; you must inspect the implementation and call chain.

### 15.4. "Private instance methods cannot use `@SafeVarargs`"

Incorrect on Java 17+. Since Java 9, private instance varargs methods are allowed to use the annotation. Do not confuse that rule with public, non-final, overridable instance methods.

### 15.5. "Just adding `@SuppressWarnings("unchecked")` at the caller is enough"

Not guaranteed. Suppression does not change runtime semantics and does not resolve the root risk in the method. It also hides other warnings if scoped too broadly. For an eligible safe API, `@SafeVarargs` is the more specialized mechanism.

### 15.6. "Changing `List<String>...` to `List<?>...` is always equivalent"

No. `List<?>` allows lists containing different element types, so changing the signature can change the contract. Use it only if the implementation relies solely on element-type-independent operations such as `size()`.

### 15.7. "All arrays are created as `Object[]`"

Inaccurate. A runtime array still has a specific erased component type (e.g., `List[]`). The array simply cannot validate the `String` type argument inside the list. `Object[]` in the heap pollution example is a **valid alias** of a reference-type array, not a change to the actual array object's type.

### 15.8. "Heap pollution cannot occur without casts"

Incorrect. Aliasing via array covariance and erasure can produce a mistyped state in the example. Do not search only for `(List<String>)` and assume you have audited all risks.

### 15.9. "Use raw types to make calls easier"

Not recommended. Raw types lose compile-time generic checking and can push unchecked warnings elsewhere. Prefer a clearly typed, safe API.

### 15.10. "Once a warning disappears, tests are unnecessary"

Incorrect. Builds/tests must verify properly typed data, no array escapes, no unchecked helpers, and no runtime type errors. After refactoring annotated varargs, keep regression tests so the `@SafeVarargs` promise is not broken.

## 16. Practice exercises

**Exercise 1 — Two diagnostic sites.** Run `DeclarationCallWarningsDemo.java` with `-Xlint:unchecked,varargs`. Underline the `List<String>...` declaration line and the `count(...)` call line. Why do the two lines emit different warnings?

**Exercise 2 — Tracing the heap pollution path.** In `HeapPollutionDemo`, locate three steps: creating the `Object[]` alias, assigning `List<Integer>`, and reading the result as `String`. Why does the runtime not block it early right at the assignment?

**Exercise 3 — Fixing the implementation.** Replace the intentionally dangerous `first` method with a method that only **reads** lists without modifying or leaking the array. Verify runtime produces no more `ClassCastException` and consider correctness before adding `@SafeVarargs`.

**Exercise 4 — Annotation decision.** For a `static` method iterating over `List<T>...` and copying into a new `ArrayList<T>`, explain each condition that justifies adding `@SafeVarargs`.

**Exercise 5 — Wildcards.** Replace `List<String>...` with `List<?>...` in a function that only counts sizes. Try passing both `List<String>` and `List<Integer>`. How did the API contract change?

**Exercise 6 — Overridable method.** Try compiling `InvalidInstanceAnnotation.java`. If the class must allow overriding, propose an alternative signature or implementation structure that avoids applying the annotation illegally.

**Exercise 7 — Private method.** Run `PrivateSafeDemo` and explain why private instance methods have been permitted to use the annotation since Java 9, unlike public non-final instance methods.

**Exercise 8 — Dishonest annotation.** Run `UnsafeAnnotatedDemo` with both `-Xlint:unchecked` and `-Xlint:varargs`. Which warnings disappear, which warning is still detected, and what does runtime output?

**Exercise 9 — Collection alternative.** Convert a varargs API to `List<? extends List<String>>`. Build a comparison table of call-site ergonomics, element types, and ability to preserve the generic contract.

**Exercise 10 — Library testing.** Suppose a library has `@SafeVarargs` on a helper used by hundreds of callers. How would you check source, helpers, tests, and warnings before changing the implementation?

### Pre-merge checklist

- [ ] Separately identify **declaration-site warnings** and **call-site warnings**.
- [ ] Run `javac -Xlint:unchecked,varargs` in at least one verification step.
- [ ] Distinguish reifiable `List<?>` from non-reifiable `List<String>`.
- [ ] Do not use raw types or unchecked casts to silence warnings without proving safety.
- [ ] If `@SafeVarargs` is used, the method/constructor belongs to an eligible category.
- [ ] Audited array aliases, invalid type writes, escapes, helpers, and reflection.
- [ ] Do not mark `@SafeVarargs` on an implementation that actually causes heap pollution.
- [ ] Understand that `@SuppressWarnings` does not automatically eliminate risk from the method.
- [ ] Considered a collection-based API if varargs are unnecessary.
- [ ] Both positive compile/runtime and negative compile/runtime cases have evidence.
- [ ] Preserved the caller's generic contract; did not switch to `List<?>` if a specific type is required.
- [ ] Reviewers have enough context to understand why the annotation is justified, not merely to silence warnings.

## Official references (still applicable)

- [Java Language Specification 17 — §9.6.4.7 @SafeVarargs](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.6.4.7): annotation usage conditions and declarer's responsibility.
- [Java Language Specification 17 — §8.4.1 Formal Parameters](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.1): variable-arity parameters and warnings related to non-reifiable types.
- [Java Language Specification 17 — §15.12 Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12): how variable-arity calls are processed.
- [Java Language Specification 17 — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.7): distinguishing reifiable and non-reifiable.
- [Java SE 17 — SafeVarargs Annotation API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/SafeVarargs.html): explanation of the annotation and effects at declarations/call sites.
- [Java SE 17 — javac Documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): how to use `-Xlint` and inspect diagnostics.

**Conclusion:** Generic varargs with non-reifiable types can cause `javac` to warn **at the declaration site** due to heap pollution risk and **at the call site** because the compiler must create a varargs array. `@SafeVarargs` is the right tool when **the implementation is genuinely safe and belongs to an allowed category**, not a way to force the compiler to stay quiet. To eliminate the risk, understand arrays, erasure, alias paths, and generic contracts — then verify with **lint + runtime testing + implementation review**.