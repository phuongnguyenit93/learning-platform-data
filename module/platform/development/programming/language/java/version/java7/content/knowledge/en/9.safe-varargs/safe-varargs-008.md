# Auditing Reference Escapes and Writes to Varargs Arrays in Java

## 1. Goal and issues to detect

A Java method using a *variable arity* (`varargs`) parameter lets callers pass multiple arguments of the same kind:

~~~java
static void printAll(String... values) {
    for (String value : values) {
        System.out.println(value);
    }
}
~~~

Behind the `...` syntax, the `values` parameter is **an array**. When the element type includes generic parameters, such as `List<String>...` or `List<T>...`, the program must be audited carefully because **type erasure** can leave the runtime array without enough information to block an invalidly typed write.

This lesson focuses on two practical questions when reading or reviewing a varargs method:

1. **Is there any path writing to the varargs array?** Including direct writes `args[0] = ...`, writes via `Object[]`, using array-manipulating utilities, or letting another function write to it.
2. **Does a reference to the varargs array escape scope?** For example, returning the array directly, storing it in a field, passing it to a callback/lambda used later, returning an array-backed view, or passing it to an API that might retain it.

If a varargs array is miswritten or exposed to uncontrolled code, a reference declared as `List<String>[]` can end up holding a `List<Integer>` element. That is **heap pollution**: actual data violates the generic contract that other code trusts. The error may surface later as a `ClassCastException` on read.

**Lesson objectives:** know how to locate both **write paths** and **reference escape paths**, explain why they are dangerous with non-reifiable types, distinguish cases that merely cause side effects without heap pollution, fix issues with defensive copies/collections, and apply `@SafeVarargs` only when the implementation genuinely satisfies the safety promise.

**Version:** `varargs` and generics remain widely used in modern Java; `@SafeVarargs` has existed since Java 7 and these rules remain in force. Main examples use **Java 21** to avoid depending on legacy JDKs or legacy APIs.

## 2. How do varargs arrays actually work?

When declaring:

~~~java
static void inspect(List<String>... batches) {
    System.out.println(batches.length);
}
~~~

this is an **illustrative method**, requiring `import java.util.List` and placement inside a class to run. To the compiler, the type of `batches` in the method body is `List<String>[]`.

A multi-argument call:

~~~java
inspect(List.of("A"), List.of("B"));
~~~

uses a *variable arity invocation*: the compiler creates an appropriate argument array to pass to the method. However, Java has no runtime array with a distinct component class named `List<String>`. Due to **type erasure**, the runtime component type of the array created for that call is `java.util.List`. A runtime array can distinguish `String[]` from `Integer[]`, yet **cannot** distinguish `List<String>[]` from `List<Integer>[]` at the component-class level.

| Type in source code | Runtime type information | Consequence on write |
| --- | --- | --- |
| `String[]` | Component type `String` | Writing an `Integer` via `Object[]` triggers `ArrayStoreException` |
| `List<String>[]` created by generic varargs | Actual component type `List` | A `List<Integer>` still passes the array store check |
| `List<?>[]` | Component type `List`; wildcard promises no element type | Elements must not be read as `String` without checking |
| `List<T>...` | Generic `T` is erased | Must audit swapping array slots or letting the array escape |

Java does not allow directly creating `new List<String>[2]` because `List<String>` is a **non-reifiable** type. Generic varargs is still allowed, though it can emit **unchecked** warnings at the declaration and where the compiler creates the array at the call site. Warnings are a sign to review; **not** proof that every varargs method already has a bug.

### 2.1. Why is `Object[]` a dangerous write path?

~~~java
static String poisonArray(List<String>... batches) {
    Object[] alias = batches;
    alias[0] = List.of(404);
    return batches[0].get(0);
}
~~~

This is an **intentionally unsafe illustrative snippet**. `alias` and `batches` point to the same array. The write `alias[0] = List.of(404)` succeeds because the new element is still a `List` at runtime. Yet the `batches[0]` declaration promises `List<String>`, so when `get(0)` is read as a `String`, runtime throws `ClassCastException`.

**The failure site can differ from the violation site.** Heap pollution happens when the array reference is replaced with contract-breaking data; `ClassCastException` occurs when the program actually demands the value as a `String`. Therefore, when debugging a cast error at a read site, trace **write paths** elsewhere.

### 2.2. Not every array write causes heap pollution

Suppose a method is:

~~~java
static void replaceFirst(String... values) {
    values[0] = "updated";
}
~~~

This is an illustrative method. `String` is a reifiable type, so this write is type-valid. However, if the caller passes an **existing array** via `replaceFirst(existingArray)`, the caller's own array is modified.

Similarly, writing a compatible `List<String>` into a slot of `List<String>[]` **does not automatically** cause heap pollution, yet it can still be an **unintended side effect** if the array is shared. Distinguish **type-safety violations** from **ownership / mutation contract violations**. Audits must check both, rather than concluding "any write is definitely heap pollution."

## 3. Auditing write paths: ask "who can modify the array slots?"

A practical audit starts by identifying every reference to **the varargs array itself**, not just variables holding individual lists.

### 3.1. Direct writes

~~~java
// Inside a method receiving List<String>... batches:
batches[0] = List.of("replacement");
~~~

This illustrative snippet **assumes a non-empty array**. Assigning an element of the proper generic type does not necessarily cause pollution, yet it still **replaces a reference inside the array**. If the caller passed an array directly, this mutation is observable by the caller. Do not confuse replacing `batches[0]` with adding an element to the list that `batches[0]` points to: those are two different mutations.

### 3.2. Writes via aliases or raw types

~~~java
Object[] alias = batches;
alias[0] = List.of(404); // Violates the List<String>[] contract
~~~

Writing via `Object[]` strips the compiler's `List<String>` knowledge. The runtime array store check only sees the `List` component class and misses the generic mismatch.

Similarly, casting to raw types, unchecked array types, or passing the array to a helper accepting `Object[]` can drop generic guarantees. Review both **direct** and **indirect** paths:

- `Object[] alias = batches;` and all subsequent writes to `alias`.
- `batches[i] = ...` statements and the data assigned.
- `Arrays.fill(...)`, `System.arraycopy(...)`, reflection `Array.set(...)`, `Arrays.sort(...)`, or custom utilities taking arrays: they can manipulate array slots. Not every such call is wrong; inspect each method's contract and the type of values written.
- Helpers or callbacks passed the array: does the helper **only read**, **replace elements**, **retain the reference**, or **return an alias**?
- Every cast, raw reference, and `@SuppressWarnings("unchecked")` along the data flow.

### 3.3. Writing to **list contents** versus writing to **array slots**

~~~java
// Assuming batches[0] is a mutable List<String>:
batches[0].add("new");      // Mutates the caller's LIST if shared
batches[0] = List.of("new"); // Mutates the ARRAY SLOT, leaves old list intact
~~~

Both statements are **illustrative snippets**, and `add` can throw `UnsupportedOperationException` if the list is unmodifiable such as `List.of(...)`. Even though the compiler considers both valid with respect to generic types, they act on **two different objects** and may conflict with a "read-only" API contract.

A method meant to accept inputs and build a new result should avoid both **mutating input lists** and **mutating the input varargs array**. If mutation is permitted, document it clearly in Javadoc and test when callers pass arrays directly.

## 4. Auditing reference escapes: paths to look for

*Escape* means **another code path outside the method's control can continue using the original array** after or beyond its intended lifetime. Not every pass to a helper is an escape: check whether the helper retains or publishes the reference. Common patterns:

| Code pattern | Issue to check | Resolution |
| --- | --- | --- |
| `return batches;` | Directly returns the `List<T>[]` array to callers; callers can write into array slots | Return a new result collection or a copy with a clear contract |
| `this.saved = batches;` or storing in a static field | The array outlives the call; other code can alter it | Copy into an owned storage structure and define ownership |
| `callback.accept(batches)` | The callback may write to or retain the array, especially with interfaces accepting `Object[]` | Check the callback contract; pass a snapshot if uncontrolled |
| Lambda/task captures `batches` | The array is held in a closure and used after the method returns | Create an immutable snapshot before capturing |
| `return Arrays.asList(batches);` | Returns a list **backed by** the array; `set(index, ...)` mutates the original array slot | Make a defensive copy if isolation is required |
| `Object[] alias = batches;` then passing `alias` | The alias loses generic information and allows invalid writes | Avoid writable aliases; pass an appropriate read-only collection |
| `return List.copyOf(...)` from an owned collection | Does not return the array directly; snapshot of the outer structure | Still check copy depth and element mutability |

### 4.1. Returning the array: callers can swap elements after the method ends

~~~java
static List<String>[] leakArray(List<String>... batches) {
    return batches; // EXPOSES ORIGINAL ARRAY; do not use as a safe API
}
~~~

If the caller takes the returned array and aliases it as `Object[]`, it can put a `List<Integer>` where `List<String>` is expected. The snippet above is an **unsafe illustrative method** and may trigger warnings at declaration and call sites.

A `final` local variable or a parameter marked `final` **does not prevent escaping or mutating array contents**. `final` only prevents reassigning the reference variable; it does not make the referenced object immutable.

### 4.2. Array-backed views versus defensive copies

~~~java
List<List<String>> view = Arrays.asList(batches);
~~~

This is an **illustrative snippet assuming `batches` has type `List<String>[]` and `java.util.Arrays`, `java.util.List` are imported**. `Arrays.asList` creates a fixed-size list **backed by the passed array**. You cannot `add`/`remove` to change size, yet `view.set(0, anotherList)` mutates the corresponding slot of the original array. Returning `view` externally indirectly **hands array-writing capability** to the caller.

To create a structure that does not expose the array, copy into a new collection:

~~~java
List<List<String>> snapshot = new ArrayList<>();
for (List<String> batch : batches) {
    snapshot.add(List.copyOf(batch));
}
return List.copyOf(snapshot);
~~~

This is an **illustrative snippet inside a method with an appropriate return type**, not a standalone file. `List.copyOf(batch)` copies each sub-list structure into an unmodifiable form; `List.copyOf(snapshot)` makes the outer container unmodifiable. No reference to the **varargs array** is published.

**Important limitation:** these copy calls **do not deep-clone element objects**. If `T` is a mutable object, callers can still modify the state of those objects themselves. `List.copyOf(...)` also rejects `null` elements; production code needs an explicit null contract or an appropriate copying mechanism.

### 4.3. Escaping through callbacks or asynchronous code

~~~java
// Illustrative snippet: passing the raw array to code that might retain it:
callback.accept(batches);

// If the callback runs later, create an explicit snapshot first:
List<List<String>> snapshot = new ArrayList<>();
for (List<String> batch : batches) {
    snapshot.add(List.copyOf(batch));
}
callback.accept(List.copyOf(snapshot));
~~~

The two calls are **two illustrative options**, not sequential code recommended to run back-to-back. `callback` must have the appropriate type for each option. The goal is to contrast **passing the array directly** with **passing a copied data collection**. Code outside the method can still share mutable elements if the copy is only collection-level; decide carefully what degree of immutability is actually needed.

## 5. Complete Java 21 example: safe read, safe copy, escape, and invalid write

Create the file `src/main/java/demo/VarargsReviewExample.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class VarargsReviewExample {
    private VarargsReviewExample() {}

    @SafeVarargs
    static <T> List<T> flatten(List<? extends T>... batches) {
        List<T> copy = new ArrayList<>();
        for (List<? extends T> batch : batches) {
            copy.addAll(batch);
        }
        return List.copyOf(copy);
    }

    @SafeVarargs
    static <T> List<List<? extends T>> snapshot(List<? extends T>... batches) {
        List<List<? extends T>> copy = new ArrayList<>();
        for (List<? extends T> batch : batches) {
            copy.add(List.copyOf(batch));
        }
        return List.copyOf(copy);
    }

    static List<String>[] leakArray(List<String>... batches) {
        return batches;
    }

    static String poisonArray(List<String>... batches) {
        Object[] alias = batches;
        alias[0] = List.of(404);
        return batches[0].get(0);
    }

    static void modifyCaller(String... values) {
        values[0] = "modified";
    }

    public static void main(String[] args) {
        System.out.println("flatten=" + flatten(List.of("Java"), List.of("21")));
        System.out.println("snapshot=" + snapshot(List.of("A"), List.of("B")));

        try {
            System.out.println("poison=" + poisonArray(List.of("safe")));
        } catch (ClassCastException ex) {
            System.out.println("poison=ClassCastException");
        }

        List<String>[] escaped = leakArray(List.of("before"));
        Object[] alias = escaped;
        alias[0] = List.of(99);
        try {
            String text = escaped[0].get(0);
            System.out.println("escaped=" + text);
        } catch (ClassCastException ex) {
            System.out.println("escaped=ClassCastException");
        }

        String[] original = {"original"};
        modifyCaller(original);
        System.out.println("caller=" + Arrays.toString(original));
    }
}
~~~

From the directory containing `src/`, using a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/VarargsReviewExample.java
java -cp out demo.VarargsReviewExample
~~~

**Exact stdout output:**

~~~text
flatten=[Java, 21]
snapshot=[[A], [B]]
poison=ClassCastException
escaped=ClassCastException
caller=[modified]
~~~

### Line-by-line interpretation

**`flatten=[Java, 21]`:** `flatten` only reads the inputs and builds a new `ArrayList<T>`. It does not return, store, or write slots of the `batches` array. `@SafeVarargs` is justified here, not a way to "mask" dangerous behavior.

**`snapshot=[[A], [B]]`:** `snapshot` creates a new collection structure; it also uses `List.copyOf(batch)` to isolate the sub-lists themselves from external structural edits. The inner elements are `String`, so there is no mutable-object issue in this example. The code never publishes the varargs array.

**`poison=ClassCastException`:** `poisonArray` writes a `List<Integer>` via an `Object[]` alias into an array whose signature promises `List<String>[]`. There is no `ArrayStoreException` on write because the runtime component type is `List`. The failure only appears when reading as `String`.

**`escaped=ClassCastException`:** `leakArray` returns the array reference directly. After the method ends, the caller can still write into the array via `Object[]`. The test intentionally induces pollution and a read failure to show that **reference escapes can hand unwanted write capability to external code**.

**`caller=[modified]`:** `modifyCaller` has a `String...` parameter, which is a reifiable type unrelated to generic heap pollution in this example. However, the caller passed an **existing `String[]` array**, so assigning to `values[0]` directly mutates that array. That is another bug regarding **mutability/ownership** that varargs code reviews must also catch.

### Compiler warnings are part of the test

The source intentionally contains two unsafe methods (`leakArray`, `poisonArray`). With `javac --release 21 -Xlint:all`, compilation **succeeds** and is expected to emit four unchecked warnings:

- Two warnings at each method's declaration along the lines of `Possible heap pollution from parameterized vararg type List<String>`.
- Two warnings at the corresponding call sites along the lines of `unchecked generic array creation for varargs parameter of type List<String>[]`.

Paths, line numbers, and warning formatting depend on the machine. The two `@SafeVarargs` methods (`flatten`, `snapshot`) emit no warnings in the tested example because their bodies neither publish nor miswrite the array. **Do not put `leakArray`/`poisonArray` into production APIs**; they exist solely to observe the risks.

## 6. Evaluating `@SafeVarargs`: prove it, never trust blindly

`@SafeVarargs` states that the author has verified the method/constructor body **performs no potentially unsafe operations on the varargs array**. It suppresses certain *unchecked warnings* at the declaration and **call sites**, yet does not alter runtime type checks and does not automatically prove the implementation is right.

### 6.1. When is the annotation valid?

In Java 21, `@SafeVarargs` can only be placed on:

- Constructors accepting varargs.
- `static` methods accepting varargs.
- `final` instance methods accepting varargs.
- `private` instance methods accepting varargs.

Do not place it on overridable instance methods or methods without varargs. For varargs with reifiable component types such as `String` or `int`, the annotation is usually unnecessary because the generic-varargs warnings discussed here do not arise.

### 6.2. Mistake: applying the annotation to an unsafe method

~~~java
@SafeVarargs // INTENTIONALLY SEMANTICALLY WRONG: annotation does not fix heap pollution
static void mislabel(List<String>... batches) {
    Object[] alias = batches;
    alias[0] = List.of(404);
}
~~~

This is a **counterexample snippet**, not code to use. Even if the code emits fewer unchecked warnings as expected, it still allows writing an invalid reference. The `SafeVarargs` Javadoc includes a similar example; the compiler does not necessarily detect and forbid every dangerous operation hidden behind the annotation by the author.

A subtle point: `-Xlint:varargs` can still emit warnings **inside the body** of a method annotated with `@SafeVarargs` if the array is passed to another API or contains code the compiler deems suspicious. The annotation does not "turn off all warnings." Best practice is proving the helper's contract; when you do not need to pass the entire array, looping over each element and copying explicitly like `snapshot` is usually much easier to review.

### 6.3. Why `@SuppressWarnings("unchecked")` does not replace review

`@SuppressWarnings("unchecked")` has relatively **local** warning scope; `@SafeVarargs` can silence warnings at call sites as well. Both only affect warning reporting; neither turns a `List<Integer>` into a genuine `List<String>`.

Avoid suppressing an entire class or package. If an unchecked conversion is unavoidable, isolate it in a small helper, document the type-safety invariant, and test failure paths. If a method aliases/miswrites an array, **fix the code first**, instead of using annotations to skip review.

## 7. Compile-error test: invalid `@SafeVarargs` on an overridable method

Create a **separate file** `src/main/java/demo/InvalidAnnotation.java`:

~~~java
package demo;

import java.util.List;

public class InvalidAnnotation {
    @SafeVarargs
    public <T> void notFinal(List<T>... batches) {
        System.out.println(batches.length);
    }
}
~~~

This is a **negative compile test**; do not compile it together with the valid file above. Run:

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/InvalidAnnotation.java
~~~

The Java 21 compiler must exit with a non-zero status; key message:

~~~text
error: Invalid SafeVarargs annotation. Instance method <T>notFinal(List<T>...) is neither final nor private.
~~~

Reason: `notFinal` is an overridable instance method; `@SafeVarargs` is inappropriate because a superclass's safety commitment is not enforced when an implementation is overridden. To be valid, design the method as `final` or `private` (if appropriate for the API), or make it `static`. **Do not arbitrarily change visibility/finality just to silence warnings** if doing so breaks the inheritance contract the code needs.

Note: this error is a **compile-time error about annotation placement**, distinct from runtime heap pollution caused by `poisonArray`. Code rejected by the compiler is never executed, and filenames/line numbers in diagnostics may differ from the layout above.

## 8. Step-by-step review workflow

When encountering a method like `method(List<T>... values)`, follow this workflow instead of merely looking for `@SafeVarargs`:

### Step 1 — Check whether the element type is non-reifiable

Examples to watch: `T...`, `List<String>...`, `List<? extends Number>...`. Do not equate them with `int...` or `String...`, which have reifiable element types.

Read the method signature and generic bounds; the compiler may create an array whose runtime component lacks type-argument information. Enable `-Xlint:unchecked` or `-Xlint:all` to spot sites needing verification.

### Step 2 — Determine *ownership* of the input array

A caller can write `f(a, b)`, causing the compiler to create an array, or `f(existingArray)` to pass **an existing array directly** (if the type matches). Never assume the array inside the method is always fresh and visible only to the method.

If the code mutates the array, check whether callers are entitled to expect it to remain unchanged. Even with `String...`, mutation can still affect callers.

### Step 3 — Find all write paths

Look for index assignments, `Object[]` aliases, raw/unchecked conversions, reflection, `Arrays.fill`, `System.arraycopy`, and other methods receiving the array or its components. Inspect the **actual type of the written object**, not just the local variable's declared type.

Writing an element of the same type may be **type-safe yet violate an immutability contract**; writing an element of the wrong generic type via an alias can cause **heap pollution**. Do not conflate those two findings.

### Step 4 — Find all escape paths

Check `return values`, field assignments, retaining inside array-backed collections, captures in lambdas/tasks, passing to callbacks/visitors, or helpers that might store the array. Once a reference escapes, it can be very difficult to prove no external code ever alters its contents.

If publishing an array is unnecessary, return a **new result** or an appropriate immutable snapshot; if a structure must be kept, copy data to the right depth for the goal.

### Step 5 — Check called APIs/helpers

Do not assume every helper is read-only. If code passes the array into `Arrays.asList(values)`, remember that is a **backed view**; if the view escapes, the ability to mutate array slots escapes too. If code calls another API, read its contract: does it retain the reference, mutate it, or run asynchronously?

### Step 6 — Prove `@SafeVarargs` eligibility

Only add the annotation when the method/constructor is eligible **and** the implementation genuinely performs no dangerous actions. Consider empty arrays, `null` elements, immutable/mutable elements, pre-existing arrays, exception handling, and generic bounds.

For `List.copyOf`, remember the API **rejects `null`**. If the contract permits `null`, use a different suitable copy approach instead of assuming copying always succeeds.

### Step 7 — Test and check warnings in CI

Write a positive test for the safe path. For suspected pollution code, write an isolated test demonstrating the failure condition without shipping the buggy behavior to production. Compare actual outputs/errors. If warnings vanish after `@SafeVarargs`, still review the method logic; **never treat a clean build as proof of safety**.

## 9. Decision matrix when spotting suspicious code

| Finding | Assessment | Appropriate action |
| --- | --- | --- |
| Iterating `for (T value : values)` to read and build a new collection | Usually safe, if no array escape and no invalid write | Inspect each helper, then consider `@SafeVarargs` |
| `values[0] = compatibleValue` | Array mutation, not necessarily heap pollution | Check the contract and whether callers pass existing arrays |
| `Object[] x = values; x[0] = incompatibleValue` | Clear heap pollution risk | Remove the invalid write, eliminate the alias, or redesign |
| `return values` | Direct escape | Return a copy/different collection unless intentionally transferring ownership |
| `this.values = values` | Escape via field | Copy and manage ownership |
| `return Arrays.asList(values)` | Escape via array-backed view | Return a snapshot if isolation is needed |
| `callback.accept(values)` | Insufficient information | Read the callback contract regarding mutation/retention |
| `@SafeVarargs` on invalid-write code | Dishonest promise, warnings may be masked | Fix the code, not merely the annotation |
| `String... values` writing valid Strings | Not generic heap pollution, still a side effect | Check caller-provided arrays |
| `List.copyOf(...)` | Collection structural snapshot, unmodifiable | Check for `null` and mutable inner objects |

## 10. Practice exercises and answers

**Question 1.** Why is `return batches;` from `List<String>... batches` a red flag even if the method body never modifies the array?

**Answer:** It lets the array escape the method. Callers or other helpers can alias it via `Object[]` and place a `List<Integer>` into an array slot; later, the `List<String>[]` promise is broken. Returning it does not necessarily cause pollution at the moment of return, but it opens an uncontrolled write path.

**Question 2.** Is `Arrays.asList(batches)` an isolated copy separate from the array?

**Answer:** No. The list created by `Arrays.asList` is a **fixed-size view backed by the original array**. `set` mutates the original array, even though `add`/`remove` cannot change the number of elements.

**Question 3.** Why does `List.copyOf(Arrays.asList(batches))` differ from `Arrays.asList(batches)`?

**Answer:** `List.copyOf` produces an unmodifiable result by contract and does not publish the varargs array as a mutable backing view. However, the copy is only at the outer collection level and still holds references to the child lists/objects. The compiler may also emit `-Xlint:varargs` warnings about passing the array to a helper; explicit looping/copying like `snapshot` is easier to review.

**Question 4.** If `String[] values = {"old"}; modifyCaller(values);` runs and then `values[0]` is printed, what happens? Is it heap pollution?

**Answer:** After the call, `values[0]` is `"modified"`; the caller passed an existing array. This is a side effect that can cause bugs, yet it is not generic heap pollution because the value is still a valid `String`.

**Question 5.** A method takes `List<String>...`, only reads data, never aliases/writes the array, and builds a new result. Must varargs definitely be eliminated?

**Answer:** No. Generic varargs carry risks that must be checked, yet a read-only implementation can be safe. If the varargs design offers clear ergonomics and the method meets eligibility rules, `@SafeVarargs` expresses the author's commitment.

**Question 6.** Can `@SafeVarargs` be placed on every public instance method with `List<T>...` to reduce warnings?

**Answer:** No. Overridable instance methods that are neither `final` nor `private` are invalid for `@SafeVarargs`. Furthermore, the annotation is only valid when the implementation truly performs no unsafe operations.

**Question 7.** When a method runs `batches[0].add("x")`, is that writing into slot `batches[0]`?

**Answer:** No: it mutates the **List contents** referenced by that array slot, rather than changing the reference stored in the array slot. However, if the caller shares the same `List`, caller data can be altered; if the `List` is unmodifiable, `add` can throw `UnsupportedOperationException`. This is still a mutation path requiring audit.

## 11. Code review checklist

- [ ] Flag non-reifiable varargs element types: `T...`, `List<T>...`, `List<String>...`.
- [ ] Remember the compiler may create an array or callers may pass an existing array.
- [ ] Locate every write to array slots, both direct and via `Object[]`/raw aliases.
- [ ] Distinguish mutating an array slot from mutating an object inside a slot.
- [ ] Locate every return, field store, callback, lambda, backed view, or helper API call that could let **the array escape**.
- [ ] Clarify invariants, ownership, lifetime, and generic types of written values.
- [ ] Prefer creating a new result/immutable snapshot when publishing the array is unnecessary; check nested mutable elements and `null`.
- [ ] Verify `@SafeVarargs` is on an eligible method/constructor kind and not masking invalid behavior.
- [ ] Enable `javac -Xlint:all`; resolve warnings with reasoned code review, without suppressing an entire module.
- [ ] Run tests covering both safe paths and intentionally failing paths in an isolated environment.
- [ ] Do not equate `ClassCastException` with the moment heap pollution begins.
- [ ] When switching an API to a collection, preserve the data contract and required copy depth.

## 12. Official references (still applicable to modern Java)

- [Java Language Specification SE 21 §8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.1): varargs as an array parameter; unchecked warnings with non-reifiable element types.
- [JLS SE 21 §9.6.4.7 — `@SafeVarargs`](https://docs.oracle.com/javase/specs/jls/se21/html/jls-9.html#jls-9.6.4.7): meaning of the annotation, placement restrictions, and impact on warnings.
- [JLS SE 21 §4.12.2 — Heap Pollution](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.12.2): generic references falling outside their type-parameter contract.
- [Javadoc Java SE 21 — SafeVarargs](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/SafeVarargs.html): example of `Object[]` alias causing `ClassCastException` despite the annotation.
- [Javadoc Java SE 21 — Arrays.asList](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html#asList(T...)): fixed-size list backed by an array.
- [Javadoc Java SE 21 — List.copyOf](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): creates an unmodifiable list and forbids `null`.

**Conclusion:** With generic varargs, ask **"who can write to the array slots?"** and **"does the array escape?"** before trusting `@SafeVarargs`. Not every mutation is heap pollution, yet every write path and escape path must be accounted for by data types, API contracts, and explicit ownership. These design principles continue to apply on currently supported JDKs without relying on legacy APIs.