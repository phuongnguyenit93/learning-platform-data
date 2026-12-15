# Java 7 — Safe Varargs: Using Unchecked and Varargs Warnings in Code Inspection

## 1. Goal: turn warnings into review signals, not noise to silence

Since Java 7, Java has provided the **`@SafeVarargs`** annotation for method authors to declare that using varargs with a generic element type that cannot be fully checked at runtime is safe. This capability remains meaningful on Java 17+ and modern JDKs. Before applying the annotation, however, reviewers must understand **why the compiler warns**, whether the warning is at the **declaration or call site**, and whether the code can genuinely cause **heap pollution**.

Two `javac` diagnostic groups are used in the review workflow:

- **`-Xlint:unchecked`:** instructs the compiler to display generic operations that cannot be fully verified at compile time, including warnings related to **generic varargs declarations** and **creating generic arrays at varargs call sites**. This group also covers unchecked casts/conversions unrelated directly to varargs.
- **`-Xlint:varargs`:** instructs the compiler to warn about certain potentially unsafe uses of **the varargs parameter inside the method body itself**, especially helpful when code is already annotated with `@SafeVarargs`. Depending on the code and JDK, diagnostics may appear at call sites or when exposing the varargs array externally.

The goal is not to eliminate every warning with annotations. The right workflow is **read the warning → trace data flow → fix the design or prove safety → only then apply narrow-scope annotations/suppressions → test and continue reviewing**.

This lesson falls under the Java 7 **Safe Varargs** topic, yet uses syntax, compilers, and APIs aligned with JDK 17+. The main example provides a standalone program; invalid snippets are clearly labeled. Compiler messages can vary in formatting across JDK versions, so never write tests depending verbatim on every word in a warning.

## 2. Understanding the root: `T...` is an array and generics undergo type erasure

The syntax:

```java
static void printAll(String... items) {
    for (String item : items) {
        System.out.println(item);
    }
}
```

is an **illustrative method**, not a standalone Java file. The `items` parameter inside the method body has type `String[]`. Callers can invoke `printAll("a", "b")` or `printAll(new String[]{"a", "b"})`. When a matching array is passed directly, the method receives that array reference; varargs does not mean Java always copies the array.

With generics:

```java
static void consumeGroups(java.util.List<String>... groups) {
    for (java.util.List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

the `groups` parameter has declared type `List<String>[]`. However, due to **type erasure**, the JVM does not store the `String` type argument inside each `List` for array component checking. The array created at a variable-arity call has runtime component `java.util.List`. The compiler cannot guarantee every array element replacement is always `List<String>`; that is where warnings originate.

### 2.1. How do reifiable and non-reifiable differ?

- **Reifiable type**: type information needed for checking is available at runtime per JLS rules. Examples: `String`, `int`, `String[]`, raw `List`, `List<?>`.
- **Non-reifiable type**: type-parameter information is not preserved in full at runtime. Examples: `List<String>`, `Map<String,Integer>`, type variable `T`, and `List<String>[]`.
- `String...` has a reifiable element type, usually producing no warnings from non-reifiable varargs.
- `List<String>...` has a non-reifiable element type; a runtime array holding `List` cannot check `String` contents.
- `T...` in a generic method also typically has a non-reifiable element type; review usage even if the method is only a few lines long.

**Type erasure does not disable generics.** The compiler still checks `List<String>` in source code; only when an unsafe operation (cast, raw type, array alias, unchecked conversion...) bypasses that guarantee can the program put wrongly typed data into a generic structure.

### 2.2. Why does Java allow generic varargs if generic array creation is forbidden?

You cannot directly create the following array in the usual way:

```java
java.util.List<String>[] values = new java.util.List<String>[2];
```

This snippet **intentionally does not compile** (*generic array creation*): the `List<String>` element is non-reifiable.

Yet Java still permits declaring `void f(List<String>... xs)` to support convenient APIs. The compiler may need to perform **unchecked generic array creation** when turning individual arguments into a varargs array. It is precisely this compromise that requires authors and reviewers to pay attention to warnings.

## 3. Two `-Xlint` flags to enable during review

Run with JDK 17 or newer:

```bash
javac --release 17 -Xlint:unchecked -Xlint:varargs VarargsLintReviewDemo.java
java VarargsLintReviewDemo
```

This command is for the **complete program in Section 6**. `--release 17` targets Java 17 API/language rules; `-Xlint:unchecked` and `-Xlint:varargs` enable the warning categories of interest. Depending on compiler settings, warnings appear on **stderr during compilation**, not stdout when running the class.

| Option | What it helps detect | How to handle when seen |
| --- | --- | --- |
| `-Xlint:unchecked` | Uncheckable generic casts/conversions, non-reifiable varargs declarations, unchecked array creation at call sites | Verify data sources, generic types, and heap pollution paths; prefer fixing the design |
| `-Xlint:varargs` | Certain potentially unsafe operations on varargs parameters, even inside methods with `@SafeVarargs` | Inspect array aliases, mutations, leaks/escapes, and passing the array to other methods |
| `-Xlint:all` | Broader set of warnings, including the groups above | Reasonable when CI/teams want comprehensive scanning; may emit warnings outside varargs |
| `-Werror` | Treats compiler warnings as build errors | Enable per project policy only after having a warning-remediation plan and clear lint config |
| `-Xlint:-unchecked` / `-Xlint:-varargs` | Disables the corresponding lint group | **Not a fix:** hides type-safety signals |

**Key point:** `-Xlint:unchecked` and `-Xlint:varargs` are two distinct yet complementary groups. Never conclude code is safe merely because one group has zero warnings. `-Werror` is a build enforcement mechanism, not proof that a method is right once warnings have been suppressed.

### 3.1. Reading output at the right stage

```text
COMPILATION STAGE (javac)
  ├── warning at varargs method declaration
  ├── warning at call site creating generic array
  └── warning in method body / escape when matching lint is enabled

EXECUTION STAGE (java)
  ├── no more compiler warnings
  └── may still throw ClassCastException if heap pollution actually occurred
```

When reporting issues, record the **JDK version, `javac` command, file/line location, and warning category**, not just a cropped screenshot of one warning line. In CI, keep compiler output accessible and review by diff so new warnings are never missed.

## 4. Distinguishing three places warnings can appear

### 4.1. Warning at method declaration

```java
static void unsafe(java.util.List<String>... groups) {
    // ...
}
```

The method declares a non-reifiable `List<String>` varargs element, so the compiler may warn something like:

```text
Possible heap pollution from parameterized vararg type java.util.List<java.lang.String>
```

This message does not say every call will fail; it reminds reviewers that **the method has access to an array that can become type-polluted**.

### 4.2. Warning at varargs call site

```java
unsafe(java.util.List.of("alpha"));
```

Because the compiler must create an array for the individual `List<String>` arguments, there may be a warning like:

```text
unchecked generic array creation for varargs parameter of type java.util.List<java.lang.String>[]
```

Issues can surface **at both the declaring method and the call site**, because both places share responsibility: the method author ensures no improper writes or exposure of the array, while callers must know the call crosses a boundary not fully verified at runtime.

### 4.3. Warning about the method body despite `@SafeVarargs`

Consider an intentionally dangerous design:

```java
@SafeVarargs
static <T> T[] leakArray(T... values) {
    return values; // Lets the varargs array escape externally.
}
```

This snippet is an illustrative method **that should not be used**. Returning the array allows callers to retain or mutate an array whose runtime component does not fully represent `T`. When `-Xlint:varargs` is enabled, the compiler may warn because a **non-reifiable varargs array escapes the method**, even though `@SafeVarargs` suppressed other warnings.

Do not assume body warnings only occur when returning the array; other risks include assigning via `Object[]`, storing in fields, and passing the array to unsafe code. The compiler does not guarantee finding **all** heap pollution scenarios.

## 5. Heap pollution mechanism: when array checks no longer protect generic types

Example:

```java
static void unsafe(java.util.List<String>... groups) {
    Object[] alias = groups;
    alias[0] = java.util.List.of(42);
    String value = groups[0].get(0);
    System.out.println(value);
}
```

This is an **intentionally unsafe method**. Analysis:

1. `groups` has declared type `List<String>[]`, yet the array created at runtime has component `List`.
2. Because of array covariance, the `groups` reference can be assigned to `Object[] alias`.
3. `alias[0] = List.of(42)` writes a `List<Integer>`. Runtime only confirms the element is a `List`; it cannot verify it is a `List<String>`.
4. `groups[0].get(0)` actually returns an `Integer`. Assigning to `String value` makes the compiler require a cast to `String`; the JVM throws `ClassCastException` at the **read step**, potentially far from where type pollution happened.

This is heap pollution: a generic variable promises type `A` at declaration, yet actual data violates `A` due to an unchecked operation.

### 5.1. Why is `ArrayStoreException` not thrown immediately on write?

Compare two cases:

```java
Object[] strings = new String[1];
strings[0] = 42; // ArrayStoreException immediately on write.
```

With `String[]`, the JVM **knows** the runtime component type is `String` and rejects `Integer`.

```java
Object[] lists = new java.util.List[1];
lists[0] = java.util.List.of(42); // Allowed: still a List.
```

With `List[]`, the JVM only knows component type `List`; there is no runtime check for `String` as a type argument. This exact limitation is why generic varargs demands caution.

### 5.2. Warnings are not proof of bugs, and zero warnings is not proof of safety

A method that only **iterates and reads**, without mutating/escaping the array, can often run safely even if the generic varargs declaration emits warnings.

Conversely, if `@SafeVarargs` is applied falsely, the compiler may emit fewer warnings yet the code still causes heap pollution or `ClassCastException`. Safety evaluations must rely on **full data flow**, not just warning counts.

## 6. Runnable Java 17+ program: reproducing warnings and testing results

Create the file **`VarargsLintReviewDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class VarargsLintReviewDemo {
    @SafeVarargs
    static <T> List<T> snapshot(T... items) {
        List<T> result = new ArrayList<>();
        for (T item : items) {
            result.add(item);
        }
        return result;
    }

    @SafeVarargs
    static void readOnly(List<String>... groups) {
        for (List<String> group : groups) {
            System.out.println("read: " + group.get(0));
        }
    }

    static void unsafe(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = List.of(42);
        String value = groups[0].get(0);
        System.out.println(value);
    }

    public static void main(String[] args) {
        readOnly(List.of("A"), List.of("B"));
        System.out.println("copy: " + snapshot("x", "y"));

        try {
            unsafe(List.of("first"));
        } catch (ClassCastException ex) {
            System.out.println("caught: " + ex.getClass().getSimpleName());
        }
    }
}
```

Run:

```bash
javac --release 17 -Xlint:unchecked -Xlint:varargs VarargsLintReviewDemo.java
java VarargsLintReviewDemo
```

**Compilation** produces warnings tied to `unsafe(List<String>...)`: one warning at the declaration and one warning at the call `unsafe(List.of("first"))` when the corresponding lint groups are enabled. Do not include those warnings in "runtime stdout," as they are `javac` diagnostics. Line numbers/message formatting may vary across JDKs and flags.

**Stdout when running the program:**

```text
read: A
read: B
copy: [x, y]
caught: ClassCastException
```

Analysis:

- `readOnly` has `@SafeVarargs` and neither mutates nor leaks the array; it only retrieves the first element of each `List<String>`. With valid arguments, behavior is safe and clear.
- `snapshot` accepts generic varargs and copies each element into a new `ArrayList`; it **does not return the varargs array** to callers.
- `unsafe` has a generic varargs signature yet takes an `Object[]` alias and replaces a `List<String>` with a `List<Integer>`; the array's runtime check misses the wrong type argument.
- When reading the `Integer` as a `String`, `ClassCastException` occurs; catching it in `main` merely keeps the demo's stdout deterministic. **Real applications must fix the source of type pollution**, never treating `catch (ClassCastException)` as a safety measure.

### 6.1. Why do safe methods still not need the annotation in all cases?

`readOnly` and `snapshot` use `@SafeVarargs` because they work with non-reifiable element types in an eligible context. However, `static void words(String... s)` has reifiable elements, so the compiler does not need the same level of non-reifiable warnings, and **`@SafeVarargs` is normally unnecessary**.

### 6.2. Warnings on the demo are intentional

A CI command such as:

```bash
javac --release 17 -Xlint:unchecked -Xlint:varargs -Werror VarargsLintReviewDemo.java
```

is expected **to fail the build** because the demo intentionally contains unsafe warnings. That demonstrates how `-Werror` enforces warnings, not that `javac` is wrong. In real implementations, remove the unsafe behavior or change the API before enabling the gate, rather than suppressing an entire warning group to "make it pass."

## 7. How to review a method with `@SafeVarargs`

Standard annotation usage:

```java
@SafeVarargs
static <T> List<T> snapshot(T... items) {
    List<T> result = new java.util.ArrayList<>();
    for (T item : items) {
        result.add(item);
    }
    return result;
}
```

This is an **illustrative method**, in a class that imports `List`. The valid commitment here is:

1. Never write wrongly typed values into the `items` array.
2. Never return or store the `items` reference for code that might perform unsafe operations.
3. Never call another method known to mutate the array with wrong types.
4. Create a new collection and copy each element into it. Callers do not receive a view backed directly by the varargs array itself.

With real code, reviewers should perform a **data-flow audit**: from the moment the array enters the method to every place it is read, written, passed, stored, or returned.

### 7.1. Eligibility conditions for applying the annotation

On Java 17+, `@SafeVarargs` is permitted on:

- **constructors** declaring varargs;
- `static` methods;
- `final` instance methods;
- `private` instance methods (permitted since Java 9).

These methods **cannot be overridden** in a way that breaks the promise. A non-`final`, overridable instance method `public void process(T... args)` is not a valid target to arbitrarily slap `@SafeVarargs` onto. The annotation is also meaningless on non-varargs methods.

**Historical note:** Java 7 introduced `@SafeVarargs`, while applying it to `private` methods was an expansion in later Java versions. Examples using JDK 17+ can rely on the current rule rather than teaching the old restriction as still active.

### 7.2. Patterns requiring special scrutiny

| Code pattern | Review question |
| --- | --- |
| `Object[] alias = args;` | Are there writes through the alias that violate generic types? |
| `args[i] = ...` | Are values guaranteed compatible with the element type at all call sites? |
| `return args;` | Does a non-reifiable array escape externally where it could be mutated? |
| `this.saved = args;` | Does it store an array that the caller might own and mutate later? |
| `otherMethod(args);` | Does the other method only read, or might it mutate/retain the array? |
| `Arrays.asList(args)` | Does it return an array-backed view directly to the caller? |
| `(List<String>[]) raw;` | On what invariant does the unchecked cast rely, and where is that invariant proven? |
| `@SuppressWarnings(...)` | Does it hide warnings instead of fixing a bug, or is the suppression scope too broad? |

Not every operation like `args[i] = value` is automatically invalid for every generic varargs, yet **even one invalidly typed write path or one uncontrolled escape path** can invalidate the `@SafeVarargs` promise.

### 7.3. Array aliasing and caller responsibility

A caller can pass an **existing array**:

```java
String[] originals = {"before"};
someMethod(originals);
```

With signature `someMethod(String... values)`, the method can see the `originals` array itself, and mutations can affect the caller. Thus reviews must check **both calls passing individual values and calls passing an existing array**. Especially if a method returns an array-backed view or stores the array reference, the design needs an explicit ownership contract.

## 8. `-Xlint:varargs` warnings still deserve attention after @SafeVarargs

A common misconception: "Once `@SafeVarargs` is there, all varargs warnings can be ignored." False.

Example not to use:

```java
@SafeVarargs
static <T> T[] expose(T... xs) {
    return xs;
}
```

Here the author promised safety yet let the varargs array itself escape. With a non-reifiable element type, letting callers receive and manipulate the array can lead to type errors, and the compiler may emit a warning under `-Xlint:varargs`. **Even if a particular compiler version does not warn on that exact line, reviewers must still scrutinize what returning the array implies.**

An adjustment when callers need a collection instead of an array:

```java
@SafeVarargs
static <T> List<T> snapshot(T... xs) {
    List<T> copy = new java.util.ArrayList<>(xs.length);
    for (T x : xs) {
        copy.add(x);
    }
    return copy;
}
```

This illustrative method makes a **structural list copy**, without deep-cloning inner objects. If elements are mutable, both the caller and the new list still reference the same objects. Guaranteeing the generic varargs array does not escape differs from guaranteeing every element is immutable.

### 8.1. Be careful with `Arrays.asList`

```java
static <T> List<T> viewOf(T... xs) {
    return java.util.Arrays.asList(xs);
}
```

This illustrative snippet returns an **array-backed list**. It does not automatically fail in every case, yet can allow the varargs array to be modified through the list view, depending on caller and type `T`. In a generic varargs method, this is a sign reviewers must evaluate carefully; never mechanically add `@SafeVarargs`.

If a separate list is genuinely needed, `new ArrayList<>(Arrays.asList(xs))` copies the elements into a new list. Or use a loop like `snapshot` so the intent "do not expose array" is unmistakable.

### 8.2. Does @SafeVarargs perform runtime checks?

**No.** It generates no runtime guard for `List<String>[]`, does not reify `T`, and does not block aliasing via `Object[]`. It primarily lets the compiler/callers suppress specific warnings based on the author's commitment, which makes thorough review even more critical when the annotation is present.

## 9. When to use @SuppressWarnings and how to use it responsibly

`@SuppressWarnings("unchecked")` is a valid Java annotation for unchecked operations with a concrete justification, yet **it is not equivalent to `@SafeVarargs`**.

- `@SafeVarargs`: commitment on a **varargs method/constructor** under language rules, affecting how the compiler handles warnings at call sites.
- `@SuppressWarnings("unchecked")`: asks **not to display unchecked warnings within the annotated scope**; offers no equivalent API guarantee to all callers.
- `@SuppressWarnings("varargs")`: can be used in specific situations to suppress a varargs warning proven safe, yet the justification must be reviewed thoroughly. Never use it to mask dangerous array exposure/mutation.

Small-scope example:

```java
static <T> T castFromValidatedBoundary(Object value, Class<T> type) {
    return type.cast(value); // Runtime-checked cast, no unchecked cast needed.
}
```

This is an **illustrative method** showing how to **prefer eliminating the unchecked cast altogether** using a runtime-checked API. When `Class<T>` is available and data must match that type, `Class.cast` usually expresses the check better than `(T) value` on an erased type variable.

When an unchecked cast at a library/serialization boundary cannot be replaced, document the invariant and narrow suppression to the minimum possible scope. Illustrative example of a *data region already validated by another API*:

```java
@SuppressWarnings("unchecked")
static <T> List<T> fromTrustedList(Object data) {
    // Use only when an external invariant guarantees:
    // data is genuinely a List<T> for the call site's exact T.
    return (List<T>) data;
}
```

The snippet above is **not automatically safe**; it only illustrates the suppression technique. You cannot infer `List<T>` by checking `data instanceof List<?>`, because that check does not prove every element is `T`. Application code should perform real validation or redesign the API instead of naming something "Trusted" and assuming every caller complies.

**For varargs:** prefer making the method genuinely safe and using `@SafeVarargs` on an eligible declaration, rather than spreading `@SuppressWarnings("unchecked")` across an entire class.

## 10. Triage workflow when CI reports new varargs/unchecked warnings

**Step 1 — Pinpoint the exact warning.** Record file, line, lint level, JDK, and location: declaration, call site, or method body. If a warning involves a generic cast outside varargs, fix it at that cast's source rather than trying to cure it with `@SafeVarargs`.

**Step 2 — Inspect the varargs element type.** `String...` or `List<String>...`? For `T...`, how is `T` erased? What can be checked at runtime?

**Step 3 — Trace the array from input to output.** Look for `Object[]` aliases, `return args`, field storage, passing to helpers, raw types/unchecked casts, and element assignments.

**Step 4 — Determine the real impact.** Could `List<Integer>` be inserted where `List<String>` is declared? Could a method mutate an array the caller owns? Could `ClassCastException` occur elsewhere?

**Step 5 — Fix the root if unsafe.** Remove aliases and mutations, copy appropriately, use a collection, change the signature, or clarify ownership. **Never catch `ClassCastException` as normal control flow.**

**Step 6 — If safe and non-overridable, consider @SafeVarargs.** Verify the method/constructor belongs to an eligible category; review the entire body and all helper calls. Never annotate code merely because the build has warnings.

**Step 7 — Re-run lint to verify.** Enable both `-Xlint:unchecked` and `-Xlint:varargs`. If warnings remain, check whether they are valid cases with explicit invariants or need further fixes.

**Step 8 — Add boundary tests.** Calls with one/all elements, existing arrays, subtypes, nested generics, error paths, and helper call paths. Tests do not replace data-flow review, yet help guard against regressions.

**Step 9 — Assess warning debt.** If the project has legacy warnings, plan remediation by group/path rather than blanket suppression. You can apply `-Werror` only to cleaned modules or batches so unrelated warnings do not block work.

**Step 10 — Briefly document the review decision.** "Safe because read-only, no mutation/escape, called helper X retains no array" is far more useful than "add @SafeVarargs to silence warning."

## 11. When to fix by dropping generic varargs

When an API inherently accepts a collection, the signature:

```java
static void handleGroups(List<List<String>> groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

is often clearer than `List<String>...` and **avoids creating a varargs array with non-reifiable elements**. This method is an illustrative snippet without `main`.

Java 17+ callers can write:

```java
handleGroups(List.of(
        List.of("a", "b"),
        List.of("c")));
```

Distinguish clearly: a `List<List<String>>` API does not guarantee data was never polluted elsewhere, yet it **eliminates one specific risk path** tied to generic varargs arrays.

If callers want multi-argument syntax, a genuinely safe `@SafeVarargs` helper can still be a good design. There is no rule that "all generic varargs are bad"; the choice rests on semantics and invariants.

### 11.1. Avoid casting generic arrays to satisfy signatures

The following method is not a recommended fix:

```java
@SuppressWarnings("unchecked")
static List<String>[] makeGroups(int n) {
    return (List<String>[]) new List<?>[n];
}
```

This is an example of **unsafe design**: the cast does not check `String` inside the lists. It may quiet the compiler yet creates no runtime check equivalent to a real `List<String>[]`. If multiple groups are needed, use `List<List<String>>`. If the problem truly demands an array with a reifiable component, use an appropriate reifiable component type and design explicit checks.

### 11.2. Long-term storage: copy or retain reference?

If a method only iterates and finishes, it does not need to store the array. If long-term storage is needed, copy per contract, e.g., creating a new `ArrayList`. However, **structural copying** does not turn all inner objects into immutable ones. If elements are mutable and callers continue modifying them, design deep copies or explicit ownership according to business rules; `@SafeVarargs` does not solve that.

## 12. Lint in IDEs, builds, and CI: a sustainable convention

A workable workflow for Java teams:

1. **Same JDK toolchain and target release** across local and CI. Example commands use `--release 17`; do not assume all JDKs format warnings verbatim identically.
2. **Ensure the compiler actually enables warnings**, not merely an IDE checkbox ignored by the build. With `javac`, run with both flags mentioned.
3. **Prioritize new warnings in diffs**: prevent new code from introducing `unsafe varargs` without explanation.
4. **Have a `@SafeVarargs` policy in code reviews**: reviewers must inspect the whole array, secondary calls, and how data is returned.
5. **Suppress only purposefully**: smallest scope, explicit invariant, strong tests; never default to suppressing an entire file/module.
6. **Enforce sensible gates**: `-Werror` once the team controls warnings or on strict modules; do not enable system-wide and immediately silence everything for a green build.
7. **Archive build logs** when new warnings appear; they help cross-reference category, file, line, and JDK updates.
8. **Re-review code after refactors**: adding one helper, storing an array in a field, or changing to return an `Arrays.asList` view can break an old promise even when the annotation itself did not change.

### 12.1. Decision matrix for handling warnings

| Code situation | Recommended action |
| --- | --- |
| `String...`, no non-reifiable generics | Usually use directly; `@SafeVarargs` not needed |
| `List<String>...` read-only, no array leak, `static`/`final`/`private` method | Can prove safe and then apply `@SafeVarargs` |
| Method writes via `Object[]` alias breaking generic types | **Fix the code**, eliminate the unsafe operation |
| Method returns non-reifiable `T[]` to uncontrolled callers | Revisit API, avoid array escape, consider collection/copy |
| Method has generic unchecked cast unrelated to varargs | Do not use `@SafeVarargs` to fix it; handle the cast or runtime check |
| API accepts multiple groups as dynamic data | Prefer `Collection`/`List` if semantics fit |
| Warning exists whose source is unclear | Keep the warning and investigate before annotating/suppressing |
| Suppression needed at a verified boundary | Narrow scope, document invariant, test, and review regularly |

## 13. Distinguishing warnings from compile-time errors and runtime errors

| Signal kind | Example | Can it run? | What to do |
| --- | --- | --- | --- |
| **Unchecked warning** | `List<String>...` and compiler creates generic array at call site | Usually still compiles and runs unless `-Werror` is set | Review data flow and prove/fix safety |
| **Varargs warning** | Exposing varargs parameter despite `@SafeVarargs` | Usually a warning, depending on code/flags | Review array escape and annotation |
| **Compile-time error** | `new List<String>[2]` | No | Use a collection or appropriate reifiable type |
| **Compile-time error** | Placing `@SafeVarargs` on an invalid overridable instance method | No | Change design/syntax; never drop the annotation without review |
| **Runtime `ArrayStoreException`** | Writing `Integer` into `String[]` | Method runs up to the write then fails | Fix write violating runtime component type |
| **Runtime `ClassCastException`** | After heap pollution, reading `Integer` as `String` | May appear much later | Fix the site polluting the generic type |

**Warnings are not exceptions.** They cannot be caught with `try/catch` at runtime. Conversely, a method can throw `ClassCastException` even without compiler warnings if the unsafe behavior sits behind a suppression or across an uncontrolled boundary.

## 14. Common mistakes when "cleaning up warnings"

**Mistake 1 — Turning off `-Xlint:unchecked` for a clean build.** Warnings disappear from logs; heap pollution risk does not disappear on its own.

**Mistake 2 — Adding `@SafeVarargs` to every method with `...`.** The annotation is for eligible cases and placements; with reifiable `String...` it is normally unnecessary. Misusing it on unsafe methods masks call-site warnings.

**Mistake 3 — Thinking call-site warnings are entirely the caller's fault.** Method authors also bear responsibility for safe array handling. Review both sides.

**Mistake 4 — Thinking a declaration warning proves the method definitely throws ClassCastException.** Warnings reflect non-reifiable type risk; a read-only method can be safe.

**Mistake 5 — Placing `@SuppressWarnings("unchecked")` on an entire class.** Too broad a scope can hide unrelated unchecked casts and future warnings.

**Mistake 6 — Ignoring `-Xlint:varargs` after adding `@SafeVarargs`.** An array can still be returned/stored/passed unsafely; the annotation is not a verification tool.

**Mistake 7 — Testing calls only with separate arguments.** Callers can pass existing arrays; inspect mutation and ownership contracts.

**Mistake 8 — Assuming `Arrays.asList(args)` copies the array.** It creates an array-backed list view; returning the view can allow array mutation elsewhere.

**Mistake 9 — Fixing warnings with raw types or unproven unchecked casts.** That only defers risk to runtime; find a way to express types properly.

**Mistake 10 — Catching `ClassCastException` instead of fixing heap pollution.** When the read fails, data was already mistyped earlier; find and remove the source.

**Mistake 11 — Thinking `-Werror` equals full static analysis.** It enforces compiler-known warnings; it does not guarantee every varargs API is safe.

**Mistake 12 — Deleting warnings after a JDK upgrade without reading new diagnostics.** New warnings or checks can reveal previously undetected bugs.

## 15. PR review checklist for generic varargs

Apply to any PR modifying or adding methods using `T...`, `List<X>...`, or similar:

- [ ] Run the compiler with `-Xlint:unchecked` and `-Xlint:varargs` on the target JDK/release.
- [ ] Note whether warnings occur at the declaration, call site, or inside the method body.
- [ ] Know whether the element type is reifiable or non-reifiable.
- [ ] Identify the runtime component type of the array created on a varargs call.
- [ ] No invalidly typed writes via `Object[]` or raw aliases.
- [ ] No unchecked casts without a proven invariant.
- [ ] No array escapes via returns, fields, callbacks, or uncontrolled methods.
- [ ] Helper calls from the method have been reviewed for mutation/retention.
- [ ] Accounted for callers passing an existing array; no accidental mutation of caller data.
- [ ] If `@SafeVarargs` is present, the method/constructor is in an eligible position and the implementation is **genuinely safe**.
- [ ] If `@SuppressWarnings` is present, scope is minimal with a verifiable justification.
- [ ] Considered a collection or copy instead of a generic varargs array where appropriate.
- [ ] Tests cover nested generics, boundaries, and failure paths; not only the happy path.
- [ ] No new warnings introduced into CI without an explicit assessment and decision.

This checklist is a review aid, not a substitute for verifying full data and ownership invariants. Checking a box as "seen" does not prove code is safe if the conclusion lacks basis.

## 16. Self-assessment questions

**1.** Why can `static void f(List<String>... groups)` emit a warning even though the compiler allows it to compile? — Because the generic type argument `String` of `List<String>` is non-reifiable; the runtime varargs array cannot fully check that type parameter.

**2.** What is the difference between `-Xlint:unchecked` and `-Xlint:varargs`? — The `unchecked` group focuses on operations not fully verifiable, including generic varargs declarations/call sites; the `varargs` group highlights potentially risky operations on varargs parameters inside implementations.

**3.** Does `@SafeVarargs` make the runtime fully aware that the array is `List<String>[]`? — **No**. The annotation does not change type erasure and does not block heap pollution.

**4.** When seeing a warning on `List<String>...`, should you immediately add `@SafeVarargs` without reading the method body? — **No**. Inspect mutations, array escapes, helper calls, and prove safety first.

**5.** Must `Object[] a = groups; a[0] = List.of(42);` throw `ArrayStoreException` when the runtime type is `List[]`? — **No**. Both `List<Integer>` and `List<String>` are `List` at runtime, so the error can surface later as a `ClassCastException`.

**6.** Why does `new List<String>[2]` fail to compile? — Because creating an array with a non-reifiable generic component cannot be fully checked at runtime.

**7.** Can `@SafeVarargs` be used on a `private` instance method in Java 17? — **Yes**, if genuinely safe. Language rules have permitted this target since Java 9.

**8.** Should `@SuppressWarnings("unchecked")` be placed on an entire package to silence warnings? — **No**. Minimize suppression scope and prove the invariant of the operation.

**9.** What does `-Werror` do? — Converts compiler warnings into build errors per configuration; it neither fixes nor proves source code safety on its own.

**10.** Is `Arrays.asList(args)` always an independent snapshot of a generic varargs array? — **No**; it is an array-backed view. To get a copy, perform an explicit copy.

**11.** When should `List<String>...` be changed to `List<List<String>>`? — When the input is inherently a set of groups, the API does not need varargs syntax, and you want to avoid non-reifiable generic arrays.

**12.** If code already annotated with `@SafeVarargs` still throws `ClassCastException` after a write via `Object[]`, what must be done? — Fix the unsafe write operation and re-audit the annotation; never rely on `try/catch` to mask the bug.

## Official documentation still applicable

- [Java Language Specification 17 §8.4.1 — Formal Parameters / Variable Arity](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.1): varargs syntax and warnings related to non-reifiable types.
- [Java Language Specification 17 §4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.6): generic type erasure model.
- [Java Language Specification 17 §4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.7): types checkable at runtime.
- [Java Language Specification 17 §9.6.4.7 — @SafeVarargs](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.6.4.7): annotation meaning and usage conditions.
- [Java SE 17 API — SafeVarargs](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/SafeVarargs.html): promise regarding non-reifiable varargs usage.
- [Java SE 17 javac documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): `-Xlint:unchecked`, `-Xlint:varargs`, `-Werror`, and `--release`.
- [Java SE 17 API — Arrays.asList](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Arrays.html#asList(T...)): array-backed view, distinguishing it from a snapshot/copy.

**Key takeaway:** **Use `unchecked` and `varargs` warnings as design-inspection signals**, never silencing them by reflex. Varargs is backed by an array; generic type arguments undergo erasure; therefore `List<String>...` requires controlling mutation, aliasing, and escaping. Apply `@SafeVarargs` only after proving the method is safe, and choose `List/Collection` when that is the right data structure.