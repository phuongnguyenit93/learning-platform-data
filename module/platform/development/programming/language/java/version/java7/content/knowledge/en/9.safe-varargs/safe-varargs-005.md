# Meaning of the `@SafeVarargs` Promise in Java: Type Safety with Generic Varargs

## 1. When does `@SafeVarargs` appear?

Varargs (variable-arity parameters) allow passing multiple values in a single method call:

```java
static int sum(int... values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

The snippet above is an **illustrative method**, which must be placed inside a class. It takes `int...`; this is a primitive element type and poses no generic heap pollution issue like `List<String>...`.

With Java generics, you might want to accept **multiple lists** and combine them:

```java
import java.util.List;

// Declaration fragment placed inside a Java class.
static void printAll(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
```

This syntax is fundamentally valid, yet Java may emit **unchecked** warnings because `List<String>` is a **non-reifiable** type: the `String` type argument is not preserved in full in the array's runtime type information. A call `printAll(List.of("A"), List.of("B"))` can also generate a warning when the compiler must create the generic varargs array at the call site.

`@SafeVarargs` addresses **the warning problem at the declaration and call sites** when the API author has verified that the method/constructor implementation **performs no unsafe operations on the varargs parameter of a non-reifiable type**.

Example:

```java
@SafeVarargs
static void printAllSafely(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
```

**This is a promise by the code author, not a runtime mechanism that checks each element.** The compiler accepts the annotation to suppress the corresponding warnings; the responsibility for proving that the method body is genuinely safe lies with the author and API reviewers.

`@SafeVarargs` was introduced in **Java 7** and remains a useful tool in **modern Java (Java 17+)**. Do not interpret "having the annotation" as meaning all code has been verified safe, or assume the annotation is obsolete.

## 2. Mechanism: why do generic varargs risk *heap pollution*?

### 2.1. Varargs is handled using an array

Consider the signature:

```java
static void consume(List<String>... groups) {
    System.out.println(groups.length);
}
```

Inside the method, `groups` takes the form of an array; at the source-code level it can be viewed as `List<String>[]`. When called with separate arguments, the compiler typically creates an appropriate array to pass into the method.

However, Java generics are handled primarily via **type erasure**: at runtime, the corresponding array is checked against element type `List`, without distinguishing whether an element is `List<String>` or `List<Integer>`. Arrays, meanwhile, have runtime type checks for the element type they store. It is this combination of **reified arrays** with **non-reifiable generics** that creates a type-safety gap.

### 2.2. What is heap pollution?

*Heap pollution* occurs when a variable of a parameterized generic type holds a reference to an object **that does not match its declared type**, commonly through arrays, raw types, unchecked casts, or unsafe aliases.

Example of the risk:

```java
// Illustrates a method body receiving List<String>... groups.
Object[] alias = groups;
alias[0] = List.of(42);
String name = groups[0].get(0);
```

- `groups` is an array of list references; it can be assigned to an `Object[]` variable due to array subtyping.
- The element `List.of(42)` is a `List<Integer>`. The array accepts it at runtime because it only checks that it is a `List`.
- `groups[0].get(0)` is used by the compiler as a `String`. When the actual value is `Integer`, the program can throw `ClassCastException`.

This is a **real runtime error**, not just a style warning. The risk deserves special attention when working with varargs arrays, `Object[]` alias variables, raw types, or letting the array reference escape outside controlled scope.

### 2.3. Difference between reifiable and non-reifiable

| Varargs type | Generic varargs issue |
| --- | --- |
| `int...` | Not varargs of a non-reifiable generic |
| `String...` | Element type `String` can be checked at runtime |
| `List<?>...` | `List<?>` is a reifiable type under Java's rules; `@SafeVarargs` is usually unnecessary |
| `List<String>...` | Non-reifiable; may produce unchecked warnings |
| `T...` in a generic method | `T` is typically non-reifiable; array usage safety must be checked |
| `List<? extends T>...` | Generic parameter with nested wildcard; typically requires similar safety evaluation |

Do not blindly add `@SafeVarargs` to every `...` parameter. Apply the annotation when there is a practical reason involving generic varargs warnings and when **both the syntactic conditions and the safety promise** are satisfied.

## 3. What exactly does `@SafeVarargs` promise?

Semantically, the method/constructor author is asserting:

> The implementation performs no operations that risk causing heap pollution or violating the type safety of the non-reifiable varargs variable it receives.

This commitment typically concerns **how the method body handles the varargs array**, not merely how the annotation is declared:

- Do not use `Object[]` aliases, raw arrays, or unchecked casts to place an element into the array that violates the declared type parameter.
- Do not expose the varargs array itself elsewhere where uncontrolled code could replace elements with invalid types, while still relying on the original generic assumption.
- Do not pass the array to callbacks or APIs capable of writing into the array in a type-breaking way.
- You may **read each list and copy elements into a new result collection** without mutating the varargs array: this is the classic pattern for an implementation that can safely make the promise.
- Ordinary object contracts still apply: sub-lists can be `null`, code can have other logic bugs, or callers might use raw types causing their own errors. `@SafeVarargs` fixes none of those.

**What is not promised:** the annotation does not guarantee every call succeeds, does not block `null`, does not verify immutability/thread safety, does not generate runtime checks for type parameter `T`, and does not fix an invalid cast.

A method with `@SafeVarargs` can still receive `[varargs]` warnings from the compiler **inside the method body** when strict lint options are enabled and risky operations are spotted. The annotation does not necessarily silence those diagnostics. At the same time, the compiler **cannot prove all kinds of violations across every execution path**, so the absence of warnings is no substitute for testing or review.

## 4. Where are warnings reduced?

Consider an unannotated method:

```java
import java.util.List;

public final class NoPromise {
    public static void join(List<String>... groups) {
        for (List<String> group : groups) {
            System.out.println(group);
        }
    }

    public static void main(String[] args) {
        join(List.of("a"), List.of("b"));
    }
}
```

When compiling this code with:

```bash
javac -Xlint:all -encoding UTF-8 NoPromise.java
```

On modern JDKs, you may encounter **two warning sites**:

1. **At the declaration** `join(List<String>... groups)`: possible heap pollution from parameterized vararg type.
2. **At the call site** `join(List.of("a"), List.of("b"))`: the compiler creates a generic varargs array for the call, an operation not fully checked at runtime.

The primary purpose of `@SafeVarargs` is so an author **who has verified the implementation** can reduce the associated warnings at both the **declaration** and **call sites**. This is especially helpful for library APIs called across many modules: users do not have to see the same unchecked warning for an implementation already guaranteed by contract.

The body of `NoPromise.join` only iterates and reads the lists, so it can become a safely annotated API after review:

```java
@SafeVarargs
public static void join(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
```

This is an **illustrative method fragment**, belonging to a class that already imports `List`. Do not resolve warnings by adding the annotation to any method without reading its body or knowing whether called functions keep the varargs array safe.

## 5. Where the annotation is permitted by Java version

`@SafeVarargs` cannot be placed freely on just any method. The core reason: a safety commitment is only trustworthy if another implementation **cannot override** that method and break the promise while callers continue trusting the annotation.

| Annotation placement | Java 7/8 | Java 9+ (including Java 17+) | Reason |
| --- | --- | --- | --- |
| Constructor with varargs | Valid | Valid | Constructors cannot be overridden |
| `static` method with varargs | Valid | Valid | Static methods are not overridden via instance dispatch |
| `final` instance method with varargs | Valid | Valid | Cannot be overridden |
| `private` instance method with varargs | Not supported yet | Valid | Added in Java 9; private methods cannot be overridden |
| Ordinary overridable instance method | **Invalid** | **Invalid** | The promise is not preserved across overrides |
| Overridable `abstract` or `default` method | Invalid | Invalid | Not a fixed implementation per annotation rules |

### Valid declaration examples

```java
import java.util.ArrayList;
import java.util.List;

class Helper {

    @SafeVarargs
    static <T> List<T> copyAll(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }

    @SafeVarargs
    final <T> int count(List<? extends T>... groups) {
        int total = 0;
        for (List<? extends T> group : groups) {
            total += group.size();
        }
        return total;
    }

    // Valid since Java 9: private instance method.
    @SafeVarargs
    private <T> void inspect(List<T>... groups) {
        for (List<T> group : groups) {
            System.out.println(group.size());
        }
    }
}
```

This is an **illustrative Java class**, without `main`. Each implementation only reads data or copies elements into a new result list, without writing wrongly typed elements into the varargs array.

Constructors can also take generic varargs:

```java
import java.util.ArrayList;
import java.util.List;

class SafeListBox<T> {
    private final List<T> items = new ArrayList<>();

    @SafeVarargs
    SafeListBox(T... values) {
        for (T value : values) {
            items.add(value);
        }
    }
}
```

This is a **standalone illustrative class**: it keeps elements in a new list, rather than storing the varargs array in a field where other code could mutate the array. Constructors can use `@SafeVarargs` even without a `final` keyword.

### Invalid example

```java
import java.util.List;

class WrongTarget {
    @SafeVarargs
    public void wrong(List<String>... groups) {
        // Compile error: overridable instance method
        // is not an eligible target.
    }
}
```

This is an **intentionally non-compiling example**. The fact that `wrong` has an empty body does not make the annotation valid: `@SafeVarargs` constraints are checked independently of how safe you believe the current implementation is. You can consider `final` when it genuinely fits the inheritance design, or use a `private` method on Java 9+, instead of arbitrarily locking down a public method just to dodge warnings.

> Version note: `@SafeVarargs` debuted in Java 7; support on **private instance methods** was added in Java 9. `List.of` is used in several Java 17+ examples and is also a Java 9+ API; therefore, do not copy examples using `List.of` verbatim and assume they run unchanged on JDK 7.

## 6. An implementation that can promise safety: no mutating or leaking the array

A sensible usage pattern is merging lists into a new `ArrayList`. In this approach:

- The varargs array is used solely to **iterate** over each list.
- Elements of the `groups` array are never reassigned.
- The `groups` array is never exposed externally (not stored in a field, not returned as a mutable object to callers).
- Neither `Object[]` nor raw types are used to bypass type checks.
- The result is a new collection containing elements read with the appropriate type `T`.

```java
@SafeVarargs
public static <T> List<T> flatten(List<? extends T>... groups) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

The snippet above is a **method fragment** requiring `List` and `ArrayList` imports; a standalone runnable class is in Section 7.

Why declare `List<? extends T>` instead of `List<T>`? Because the method only **reads elements from each source list** to add them to the result; the `? extends T` wildcard lets it accept lists with compatible subtypes. However, the annotation is still needed for generic varargs when the array element is a non-reifiable type. Wildcards do not automatically eliminate all varargs risks.

Read `@SafeVarargs` as a contract that **each concrete implementation must uphold**: if you later refactor the method to store the array in global state, pass it to a function that might mutate it, or create an `Object[]` alias and write incompatible data, the original commitment must be re-evaluated.

## 7. Complete Java 17+ example that compiles and runs

The program uses the same generic varargs style across valid contexts: a `static` method, a `private static` method, and a `final` instance method. They only read source lists, compute a sum, or create a new result list.

Create the file **`SafeVarargsPromiseDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public final class SafeVarargsPromiseDemo {

    @SafeVarargs
    public static <T> List<T> flatten(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }

    @SafeVarargs
    private static <T> int sizeSum(List<? extends T>... groups) {
        int sum = 0;
        for (List<? extends T> group : groups) {
            sum += group.size();
        }
        return sum;
    }

    static final class Collector {
        @SafeVarargs
        public final <T> List<T> combine(List<? extends T>... groups) {
            List<T> result = new ArrayList<>();
            for (List<? extends T> group : groups) {
                result.addAll(group);
            }
            return result;
        }
    }

    public static void main(String[] args) {
        List<String> first = List.of("An", "Binh");
        List<String> second = List.of("Chi");

        System.out.println("names = " + flatten(first, second));
        System.out.println("total = " + sizeSum(first, second));
        System.out.println("collector = "
                + new Collector().combine(first, second));
        System.out.println("numbers = "
                + flatten(List.of(1, 2), List.of(3)));
    }
}
```

Compile in strict checking mode and run with JDK 17+:

```bash
javac -Xlint:all -Werror -encoding UTF-8 SafeVarargsPromiseDemo.java
java SafeVarargsPromiseDemo
```

The `-Xlint:all` option enables all compiler warning categories, while `-Werror` makes compilation fail if any warning occurs. In this example, the varargs usage has been verified to produce no warnings when compiled with the command above.

**Exact stdout:**

```text
names = [An, Binh, Chi]
total = 3
collector = [An, Binh, Chi]
numbers = [1, 2, 3]
```

Explanation:

1. `flatten(first, second)` accepts two `List<String>` values, iterates over them, and builds a new `ArrayList<String>`.
2. `sizeSum` iterates over the varargs array solely to read sizes, neither returning nor mutating the array.
3. `Collector.combine` is a `final` instance method so it meets the annotation's placement requirement; the merged result preserves insertion order.
4. `flatten(List.of(1, 2), List.of(3))` infers `T` as `Integer` and returns a list of numbers.
5. The annotation does not make source list elements immutable. `List.of` is a factory method creating unmodifiable lists, but that property **comes from `List.of`**, not `@SafeVarargs`.
6. The program runs on Java 17+; `List.of` requires Java 9 or later, while `@SafeVarargs` and the rules for `static`/`final` have existed since Java 7.

## 8. Breaking the promise: annotated yet still throwing `ClassCastException`

This section is essential to understand before putting `@SafeVarargs` in library code: the annotation is a **promise that can be written falsely**. The compiler does not automatically insert runtime protection against heap pollution.

Create a separate file **`UnsafePromiseDemo.java`**:

```java
import java.util.List;

public final class UnsafePromiseDemo {

    @SafeVarargs
    public static void broken(List<String>... groups) {
        Object[] alias = groups;
        alias[0] = List.of(42);

        // Compiler trusts groups[0] holds String, but at runtime it is Integer.
        String value = groups[0].get(0);
        System.out.println(value);
    }

    public static void main(String[] args) {
        try {
            broken(List.of("safe"));
        } catch (ClassCastException ex) {
            System.out.println("caught ClassCastException");
        }
    }
}
```

Compile with checks for dangerous varargs operations:

```bash
javac -Xlint:varargs -encoding UTF-8 UnsafePromiseDemo.java
java UnsafePromiseDemo
```

The compiler may emit a `[varargs]` warning right at `Object[] alias = groups;` because the varargs array risks heap pollution; the JDK version and lint flags govern how diagnostics are displayed. **Stdout on run:**

```text
caught ClassCastException
```

What happened?

1. `@SafeVarargs` suppresses unchecked warnings at the declaration/call site, **but it does not make the aliasing operation safe**.
2. The array holding `List` objects is viewed through `Object[]`; a `List<Integer>` is assigned into a slot source code assumed to be `List<String>`.
3. When Java must use the retrieved element as a `String`, the runtime value is `Integer`, triggering `ClassCastException`.
4. This example is **intentionally unsafe for learning**. Do not copy this pattern into applications or add `@SafeVarargs` to ignore warnings.

The proper fix is **not writing into the varargs array** or passing the array to code that might do so; if you need to build new data, create a separate container as in `flatten`. Removing the annotation from the dangerous method brings back the unchecked warnings at the declaration/call site, yet **does not fix the underlying bug on its own**.

## 9. Distinguishing `@SafeVarargs` from `@SuppressWarnings("unchecked")`

These are two tools serving different purposes:

| Aspect | `@SafeVarargs` | `@SuppressWarnings("unchecked")` |
| --- | --- | --- |
| Meaning | Promise that the varargs implementation performs no unsafe generic varargs operations | Asks the compiler to ignore `unchecked` warnings within the marked scope |
| Placement | Only constructors and certain varargs methods, per Java rules | Many valid declaration/scope targets depending on annotation target |
| Warning scope | Specifically targets generic varargs at declaration and call sites | Unchecked warnings within the annotated scope; carries no varargs contract |
| Do API users benefit? | Can avoid generic varargs warnings at call sites | Does not automatically create a promise at every API call site |
| Does the compiler guarantee implementation safety? | No | No |
| Replaces type-safety review? | No | No |

Do not apply both annotations to "wipe out" warnings without understanding their origin. When working with raw types or unavoidable unchecked casts, isolate the conversion, validate the data contract, explain the reason, and keep suppression narrowly scoped. `@SafeVarargs` is only for situations **genuinely involving non-reifiable varargs where the implementation keeps the promise**.

### Do not confuse with `@Override` or `final`

- `@Override` confirms a method overrides another method; it has nothing directly to do with safe varargs.
- `final` on a method prevents overriding, making it **eligible in placement** for `@SafeVarargs`; it does not make the method body safe.
- `private` on a Java 9+ instance method is likewise a valid placement condition, but internal logic must still be verified.
- `@SafeVarargs` does not make passed arguments immutable, does not make the array parameter `final`, and does not change how Java applies generics at runtime.

## 10. Practical considerations before annotating

### 10.1. Does the varargs array escape the method?

Audit storing, returning, or sharing **the varargs array itself**:

```java
// Illustrates a risky pattern, placed in a suitable class.
static <T> T[] expose(T... values) {
    return values;
}
```

Here the input array can "escape" to the caller. Combining generic type inference with a compiler-created array can introduce type risks at API boundaries. Never conclude this method is safe simply because there is no `values[i] = ...` assignment in the body. For list APIs, consider making a properly typed copy or returning a suitable `List<T>` instead of returning a varargs array that callers can mutate.

When the goal is simply collecting elements, an illustrative example:

```java
@SafeVarargs
static <T> List<T> toList(T... values) {
    List<T> result = new ArrayList<>();
    for (T value : values) {
        result.add(value);
    }
    return result;
}
```

This is a **method fragment**, requiring `List`/`ArrayList` imports. It returns a new list and does not share the varargs array externally. Note: object elements are copied **by reference**, not deep-copied.

### 10.2. Are there aliases, raw types, or unchecked casts?

Watch for suspicious patterns:

```java
Object[] alias = groups;
```

```java
// Sketch of risk: unsafe array cast or raw array.
List[] raw = groups;
```

These are **illustrative statements inside a method where `groups` is `List<String>...`**. Overly broad types can allow incompatible elements to be inserted into the array. Not every alias immediately causes an error, yet applying the annotation requires the author to **prove** no dangerous operations occur along the data path.

### 10.3. Can the method be overridden?

If a method can be overridden, do not use `@SafeVarargs` to promise safety for unknown implementations. One option is replacing the API with a `static` or `final` method fitting the design; another is accepting a normal collection instead of varargs so the annotation is not needed.

### 10.4. Are varargs actually needed?

If callers already have `List<List<T>>`, an API taking a collection of lists can be clearer:

```java
static <T> List<T> flattenNested(
        List<? extends List<? extends T>> groups) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

This is an **illustrative method** inside a class importing `List`/`ArrayList`. It uses no varargs parameter, thus avoiding the specific warning for generic varargs array creation. Even so, it must still handle input data and generic contracts properly. Choose this option when collection-shaped input is natural for the API; do not force callers to build nested lists solely to avoid an annotation that has already been proven safe.

## 11. Review checklist for `@SafeVarargs`

Before marking an API safe, check these questions:

1. **Parameter kind:** does the method/constructor genuinely use `...` with a non-reifiable type like `T...`, `List<String>...`, or `List<? extends T>...`?
2. **Valid placement:** is this a constructor, `static`, `final`, or `private` method (in Java 9+) rather than an overridable instance method?
3. **Varargs array:** does the implementation write into the array via aliases, raw types, or unsafe casts?
4. **Escaping references:** is the varargs array stored in a field, returned externally, or passed to an API that could break type safety?
5. **Helper behavior:** do called methods preserve the element type invariant, or do they covertly manipulate the array?
6. **Only proper warnings silenced:** are any `[varargs]`/`[unchecked]` warnings still appearing in the body, and has each been resolved in code or justified solidly?
7. **Testing:** are there tests for multiple arguments, one argument, directly passed arrays, different generic types, and `null` data cases per contract?
8. **API contract:** if the implementation is modified later, does the review process remind reviewers to re-verify `@SafeVarargs`?

Check with the compiler:

```bash
javac -Xlint:all -Werror -encoding UTF-8 SafeVarargsPromiseDemo.java
```

This option helps uncover many latent issues, **but it is not a formal proof of type safety**. Static analysis tools, tests, and source review remain essential.

## 12. Common mistakes and fixes

| Mistake | Issue | Fix |
| --- | --- | --- |
| "Having `@SafeVarargs` means the compiler verified every operation in the method." | The annotation is a programmer assertion; heap pollution can still happen | Audit aliases/array writes/array escapes, test, and run lint |
| Using `@SafeVarargs` on a non-`final`, non-`private` instance method | Not an eligible target | Change the API design or omit the annotation |
| Using `@SafeVarargs` on a `private` method in Java 7/8 | Java 9 introduced support for private instance methods | Follow the project's version rules |
| Assuming generic varargs retain `String` in the array at runtime | Type erasure drops type argument checking | Avoid unsafe array aliasing/writing |
| Mixing `List<Integer>` into `List<String>...` via `Object[]` | Heap pollution and `ClassCastException` | Never mutate the varargs array via a wider alias |
| Thinking the annotation automatically makes `List.of`/collections immutable | Unrelated to mutability | Distinguish collection factory contracts from the annotation |
| Calling `@SuppressWarnings("unchecked")` a replacement for a varargs contract | Does not express a promise at API call sites | Pick the right annotation if genuinely safe |
| Ignoring `-Xlint:varargs` warnings still appearing in the body | Suspicious operations may be present | Inspect the warning and fix the root cause instead of hiding it |
| Returning a generic varargs array directly without evaluating consequences | Can expose the array created at the call site | Consider making a separate copy/container |
| Adding `final` just to make the annotation compile | `final` does not guarantee logical safety | Verify the method causes no heap pollution |
| Equating "zero warnings" with "zero runtime errors" | Many other errors can still happen | Test and validate data per contract |

## 13. Practice exercises and answers

### Exercise 1 — Identifying the promise

```java
@SafeVarargs
static <T> List<T> copy(List<? extends T>... groups) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

**Question:** What does the annotation promise? Why does the example likely satisfy it?

**Answer:** The author asserts the implementation performs no dangerous operations on the non-reifiable varargs array. The code only iterates and copies elements into a new `ArrayList`, without reassigning array elements or passing the array to code that can mutate it. That is a common safe usage pattern, though it must still be monitored if the implementation changes.

### Exercise 2 — Which method is invalid?

```java
class Service {
    @SafeVarargs
    void process(List<String>... values) {
    }
}
```

**Question:** Does this compile on Java 17?

**Answer:** No. `process` is an overridable instance method; it is neither `final` nor `private`. `@SafeVarargs` is invalid here, even though the current body is empty.

### Exercise 3 — Two unchecked warnings

**Question:** Why can an unannotated method taking `List<String>...` warn at **both declaration and call site**?

**Answer:** `List<String>` is non-reifiable, while varargs relies on an array. The compiler needs to warn that creating and passing a generic varargs array can cause heap pollution. `@SafeVarargs` is only appropriate if the author has verified the implementation is safe.

### Exercise 4 — Heap pollution

```java
@SafeVarargs
static void broken(List<String>... groups) {
    Object[] a = groups;
    a[0] = List.of(123);
    String s = groups[0].get(0);
}
```

**Question:** What is wrong? Does the annotation prevent the error?

**Answer:** The `Object[]` alias allows placing `List<Integer>` into an array that source code assumes holds `List<String>`. Reading an element as `String` can throw `ClassCastException`. The annotation does not prevent the error; it was applied under a false promise.

### Exercise 5 — Java 7 and Java 9

**Question:** From which version is `@SafeVarargs` valid on a `private` instance method? What about `static` methods and constructors?

**Answer:** Private instance methods have been accepted since **Java 9**. Static methods, final instance methods, and constructors have been eligible targets since **Java 7**. In all cases, varargs is required and the body must genuinely be safe.

### Exercise 6 — Can `@SuppressWarnings` be used instead?

**Question:** If you put `@SuppressWarnings("unchecked")` on a method body, is it equivalent to `@SafeVarargs`'s promise for all callers?

**Answer:** No. `@SuppressWarnings` suppresses warnings within the specified scope; it does not express a specialized contract that the API's generic varargs handling is safe so that the compiler can reduce warnings at call sites like `@SafeVarargs`.

### Exercise 7 — Choosing API design

**Question:** When should you accept `List<? extends List<? extends T>>` instead of `List<? extends T>...`?

**Answer:** When the caller already has a collection of collections and accepting them in that structure fits the domain. A non-varargs parameter avoids the specific risk/warnings from generic varargs array creation. If callers want to pass separate lists and the implementation is safe, a properly annotated varargs API remains a valid choice.

## 14. Summary

`@SafeVarargs` is an **explicit commitment by the API author**, not a "magic spell" to silence warnings and get past the compiler. It makes sense when a method or constructor accepts varargs of a non-reifiable generic type and **genuinely performs no unsafe heap pollution operations** on that parameter. The compiler relies on the promise to suppress warnings at declarations and call sites; yet the code author must uphold the promise through design, testing, and review.

From Java 7 to modern Java, eligible targets are primarily **constructors**, **`static` methods**, **`final` methods**, and (since Java 9) **`private` methods**. Do not apply the annotation to overridable instance methods. Read/merge data safely, avoid writing to the array via wide aliases or leaking the varargs array, and never obscure `[varargs]` warnings pointing to dangerous code.