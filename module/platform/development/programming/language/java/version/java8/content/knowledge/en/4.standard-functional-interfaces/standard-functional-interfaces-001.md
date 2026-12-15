# Predicate and Representing Conditions in Java

## 1. What is Predicate?

In Java, **`Predicate<T>`** is a standard functional interface in the `java.util.function` package, representing a **true/false condition applied to a value of type T**. Its functional contract (SAM) is:

~~~java
boolean test(T value);
~~~

A `Predicate<Product>` can answer "is this product in stock?", `Predicate<String>` answers "is this string valid according to the rule under consideration?", and `Predicate<Integer>` answers "is this number greater than 0?". When passing a predicate to a method, we pass the **testing rule**; the receiving method is allowed to choose when and how many times to call `test`.

Minimal example (code snippet placed inside a method):

~~~java
java.util.function.Predicate<Integer> positive = n -> n > 0;

System.out.println(positive.test(12)); // true
System.out.println(positive.test(-2)); // false
~~~

In `n -> n > 0`, `n` is the input argument and `n > 0` produces a `boolean` value. The `Integer` type of `n` is inferred from the target type `Predicate<Integer>`. With a generic type `T`, the intuitive descriptor of a predicate is `(T) -> boolean`; after specifying `T = Integer`, it becomes `(Integer) -> boolean`.

**Keep in mind:** Java does not have implicit truthy values for strings or numbers like some other languages. A predicate body must produce a result of type `boolean` (it may do so via an expression returning `Boolean` followed by unboxing, though potential `null` should be avoided). A lambda like `n -> n + 1` cannot be used as a `Predicate<Integer>`.

`Predicate` was introduced in Java 8 and remains the standard way to represent conditions in modern Java, especially with Collections, Streams, Optional, and APIs accepting callbacks.

## 2. When should you pass a condition instead of writing multiple methods?

Imagine a list of products and these requirements:

- Get products priced at 100 or more.
- Get products currently in stock.
- Get products that **both** are priced at 100 or more **and** are in stock.
- Get products satisfying **at least one** of the two conditions above.

If we copy the filtering loop into multiple methods, we repeat iterating over the list and creating the result list. We can use `Predicate<Product>` to separate the **fixed filtering process** from the **varying condition**:

~~~text
filter(products, predicate)
    |
    +-- iterate over each element one by one
    +-- predicate.test(product) -> true/false
    +-- true: keep element; false: skip
~~~

A method accepting `Predicate<? super T>` can accept many rules for the same element type, including predicates handling a supertype of `T`. Callers can write lambdas, pass method references, or combine existing predicates; using predicates **does not require creating a separate interface for each condition**.

## 3. Complete runnable example: filtering a list with different conditions

Create the file **PredicateProductDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

public class PredicateProductDemo {
    static final class Product {
        private final String name;
        private final int price;
        private final boolean available;

        Product(String name, int price, boolean available) {
            this.name = name;
            this.price = price;
            this.available = available;
        }

        String getName() {
            return name;
        }

        int getPrice() {
            return price;
        }

        boolean isAvailable() {
            return available;
        }
    }

    static <T> List<T> filter(
            List<T> source, Predicate<? super T> criterion) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(criterion, "criterion");

        List<T> matches = new ArrayList<>();
        for (T item : source) {
            if (criterion.test(item)) {
                matches.add(item);
            }
        }
        return matches;
    }

    static List<String> names(List<Product> products) {
        List<String> result = new ArrayList<>();
        for (Product product : products) {
            result.add(product.getName());
        }
        return result;
    }

    public static void main(String[] args) {
        List<Product> products = Arrays.asList(
                new Product("Sach", 120, true),
                new Product("But", 30, false),
                new Product("Vo", 80, true),
                new Product("Cap", 150, false)
        );

        Predicate<Product> expensive =
                product -> product.getPrice() >= 100;
        Predicate<Product> available = Product::isAvailable;

        System.out.println(
                names(filter(products, expensive.and(available)))
        );
        System.out.println(
                names(filter(products, expensive.or(available)))
        );
        System.out.println(
                names(filter(products, expensive.negate()))
        );
        System.out.println(
                names(filter(products, p -> p.getName().length() <= 2))
        );
    }
}
~~~

Compile and run with JDK 17+ (this program also works on Java 8):

~~~bash
javac PredicateProductDemo.java
java PredicateProductDemo
~~~

Exact output:

~~~text
[Sach]
[Sach, Vo, Cap]
[But, Vo]
[Vo]
~~~

Step-by-step explanation:

1. `expensive` is the condition `price >= 100`; `available` is a method reference equivalent to `p -> p.isAvailable()`.
2. `expensive.and(available)` requires **both conditions** to be true. Only `Sach` is both priced from 100 and in stock.
3. `expensive.or(available)` requires **at least one condition** to be true; the result is `Sach`, `Vo`, `Cap` in the order they appear in the input list.
4. `expensive.negate()` inverts the expensive condition to price under 100, yielding `But` and `Vo`.
5. The lambda in the last call replaces the condition with a name length of at most two characters; only `Vo` meets the condition.

The `filter` method does not need to know "expensive", "in stock", or "short name"; it only calls `criterion.test(item)` and decides whether to keep or discard the element. That is the value of **passing a condition as a behavior parameter**.

## 4. Standard operations on Predicate

`Predicate<T>` provides the SAM method `test` and composition methods, so complex conditions can be built from smaller ones.

| Method | Nature | How to read it |
| --- | --- | --- |
| `test(T value)` | SAM, invokes the current condition | Does the value satisfy the rule? |
| `and(Predicate<? super T> other)` | AND composition, short-circuiting | Both left **and** right conditions |
| `or(Predicate<? super T> other)` | OR composition, short-circuiting | Left **or** right condition |
| `negate()` | Creates negation of the predicate | Does **not** satisfy the current condition |
| `Predicate.isEqual(targetRef)` | Static factory checking equality per `Objects.equals` | Is it equal to the target value? |
| `Predicate.not(predicate)` | Static negation factory; available since **Java 11** | Does not satisfy the passed predicate |

### 4.1. AND operation: both must be true

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;
Predicate<Integer> positiveEven = positive.and(even);

System.out.println(positiveEven.test(4));  // true
System.out.println(positiveEven.test(3));  // false
System.out.println(positiveEven.test(-2)); // false
~~~

`positive.and(even)` creates a new predicate; it **does not mutate** the `positive` object. When testing, Java calls the left predicate first. Only when the left result is `true` is the right predicate evaluated.

### 4.2. OR operation: at least one condition is true

~~~java
Predicate<Integer> negative = n -> n < 0;
Predicate<Integer> multipleOfTen = n -> n % 10 == 0;
Predicate<Integer> special = negative.or(multipleOfTen);

System.out.println(special.test(-7)); // true
System.out.println(special.test(20)); // true
System.out.println(special.test(7));  // false
~~~

In `negative.or(multipleOfTen)`, if the left side returns `true`, Java **does not need to call** the right side. Predicate AND/OR operates with short-circuit logic just like `&&` and `||` in Java.

### 4.3. Negation: `negate` and `Predicate.not`

~~~java
Predicate<String> empty = String::isEmpty;
Predicate<String> notEmpty = empty.negate();

System.out.println(notEmpty.test("Java")); // true
System.out.println(notEmpty.test(""));     // false
~~~

With JDK 11+, there is additional syntax suitable for passing a method reference into a Stream:

~~~java
java.util.function.Predicate<String> notBlank =
        java.util.function.Predicate.not(String::isBlank);
~~~

`String.isBlank()` and `Predicate.not(...)` have both been available since Java 11. `isBlank` checks if a string is empty or contains only whitespace characters; this concept differs from `isEmpty`, which only checks for length 0. Do not introduce `isBlank` or `Predicate.not` into a project compiling strictly on JDK 8 without replacing them with compatible APIs.

### 4.4. Equality comparison with `Predicate.isEqual`

~~~java
Predicate<String> isJava = Predicate.isEqual("Java");

System.out.println(isJava.test("Java")); // true
System.out.println(isJava.test("java")); // false
System.out.println(isJava.test(null));   // false
~~~

`Predicate.isEqual` is based on `Objects.equals(targetRef, candidate)`, so it handles `null` intentionally. When the target value is `null`, the predicate is equivalent to checking whether the input is `null`:

~~~java
Predicate<String> isNull = Predicate.isEqual(null);
System.out.println(isNull.test(null)); // true
~~~

For custom-defined classes, "equality" depends on how that class defines `equals`; two objects that look alike are not necessarily equal without a proper `equals` implementation.

## 5. Short-circuiting and evaluation order

Predicate composition is not merely an algebraic operation executed freely in any order. With `a.and(b)`, `a.test(value)` is called first; `b.test(value)` is only called if `a` returns `true`. With `a.or(b)`, `b` is only called if `a` returns `false`.

Illustrative example (placed inside a method that has imported `Predicate`):

~~~java
Predicate<Integer> positive = n -> {
    System.out.println("check positive");
    return n > 0;
};
Predicate<Integer> even = n -> {
    System.out.println("check even");
    return n % 2 == 0;
};

System.out.println(positive.and(even).test(-3));
System.out.println(positive.and(even).test(4));
~~~

Stdout of the **illustrative snippet**:

~~~text
check positive
false
check positive
check even
true
~~~

Adding `System.out.println` inside the predicate here is **only to observe evaluation order**. In application code, prefer predicates without side effects, because short-circuiting causes the number of calls to vary depending on data.

### Order matters when preventing `NullPointerException`

A condition often must check for non-`null` before accessing methods on an object:

~~~java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> longEnough = text -> text.length() >= 4;

Predicate<String> safe = nonNull.and(longEnough);
System.out.println(safe.test(null)); // false
~~~

`safe` does not call `text.length()` when the input is `null`. Conversely, `longEnough.and(nonNull)` would call `length()` first and could throw `NullPointerException`.

Furthermore, `and(null)` or `or(null)` themselves are invalid: the `other` parameter must not be `null`; when composing, they throw `NullPointerException`. Short-circuiting of `test` does not change the requirement to pass a valid predicate.

## 6. Predicate in Stream, Collection, and Optional

### 6.1. `Stream.filter`: producing filtered results

~~~java
List<String> names = java.util.Arrays.asList(
        "An", "Binh", "Chi", "Dung");

List<String> longNames = names.stream()
        .filter(name -> name.length() >= 4)
        .collect(java.util.stream.Collectors.toList());

System.out.println(longNames); // [Binh, Dung]
~~~

`Stream.filter` accepts `Predicate<? super T>`. It uses the `test` result to keep or discard elements in the pipeline. `filter` is an **intermediate operation**, typically executed lazily: the checks do not necessarily run immediately on the line declaring the pipeline, but are processed when a terminal operation like `collect`, `count`, or `findFirst` requests a result.

Do not assume a predicate will be called exactly once for every element in every pipeline. For instance, `findFirst` may stop after finding a matching element; optimizations/short-circuiting and parallel processing change the actual callback count and order. Write correct, stable predicates and avoid relying on side effects.

### 6.2. `Collection.removeIf`: modifying a collection directly

~~~java
java.util.List<String> names =
        new java.util.ArrayList<>(
                java.util.Arrays.asList("An", "Binh", "Chi"));

names.removeIf(name -> name.length() <= 2);
System.out.println(names); // [Binh, Chi]
~~~

`removeIf` accepts `Predicate<? super E>` and **removes elements in-place from a modifiable collection** if the predicate returns `true`. Unlike `stream().filter(...)` which builds a pipeline leading to a new result, `removeIf` mutates the original collection.

Not all collections allow removal: fixed-size collections or those not supporting removal operations may throw `UnsupportedOperationException`. The example deliberately uses a modifiable `ArrayList`.

### 6.3. `Optional.filter`: keeping a value if it meets a condition

~~~java
java.util.Optional<String> result =
        java.util.Optional.of("Java")
                .filter(s -> s.length() >= 4);

System.out.println(result.orElse("none")); // Java
~~~

`Optional.filter` returns an Optional containing the value if the predicate is true, or an empty Optional if false. For `Optional.empty()`, the predicate is **not called**. This is another case showing that the number of callback invocations is decided by the API.

## 7. Complete JDK 17+ example: checking null, blank strings, and combined conditions

The example below uses some modern APIs that are still supported: `String.isBlank()` and `Predicate.not(...)` from Java 11. They help express conditions more clearly when working with strings.

Create the file **PredicateTextDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateTextDemo {
    public static void main(String[] args) {
        List<String> inputs = Arrays.asList(
                null, "", "  ", "Java", "Lambda", "go");

        Predicate<String> nonNull = Objects::nonNull;
        Predicate<String> notBlank = Predicate.not(String::isBlank);
        Predicate<String> atLeastFour = text -> text.length() >= 4;

        Predicate<String> acceptable =
                nonNull.and(notBlank).and(atLeastFour);

        List<String> accepted = inputs.stream()
                .filter(acceptable)
                .collect(Collectors.toList());

        System.out.println(accepted);

        Predicate<String> isJava = Predicate.isEqual("Java");
        System.out.println(isJava.test("Java"));
        System.out.println(isJava.test(null));
        System.out.println(notBlank.test("  "));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac PredicateTextDemo.java
java PredicateTextDemo
~~~

Exact stdout:

~~~text
[Java, Lambda]
true
false
false
~~~

Explanation:

1. `nonNull` ensures `String`-based predicates are not called on a `null` value. Because `and` short-circuits, `notBlank` and `atLeastFour` do not run for the `null` element.
2. `Predicate.not(String::isBlank)` negates the empty/whitespace-only condition. The string `"  "` does not pass.
3. `atLeastFour` requires at least four characters, so `"Java"` and `"Lambda"` are kept while `"go"` is excluded.
4. `Predicate.isEqual("Java")` enables safe comparison with a `null` input. Matching `"Java"` returns true while `null` returns false.

**Applicability limit:** This is a JDK 17+ example and cannot compile verbatim on JDK 8 because `String.isBlank` and `Predicate.not` were introduced in Java 11. On JDK 8, you can write a custom predicate to check empty/whitespace strings per business requirements; do not silently assume `trim().isEmpty()` behaves identically to `isBlank()` for all Unicode characters.

## 8. Choosing Predicate or another functional interface?

| Need | Suitable type | SAM | Reason |
| --- | --- | --- | --- |
| Test one object | `Predicate<T>` | `boolean test(T)` | One input, returns true/false |
| Test two objects | `BiPredicate<T,U>` | `boolean test(T,U)` | Two inputs, returns true/false |
| Test an `int` | `IntPredicate` | `boolean test(int)` | Avoids `Integer` boxing |
| Test a `long` | `LongPredicate` | `boolean test(long)` | Avoids `Long` boxing |
| Test a `double` | `DoublePredicate` | `boolean test(double)` | Avoids `Double` boxing |
| Transform data | `Function<T,R>` | `R apply(T)` | Returns data, not a condition |
| Perform an action | `Consumer<T>` | `void accept(T)` | Goal is an effect/action |
| Produce a value with no input | `Supplier<T>` | `T get()` | No arguments |

`BiPredicate` example (snippet inside a method):

~~~java
java.util.function.BiPredicate<Integer, Integer> larger =
        (left, right) -> left > right;

System.out.println(larger.test(9, 4)); // true
~~~

For primitive integer streams, `IntStream.filter` takes `IntPredicate`:

~~~java
int sum = java.util.stream.IntStream.of(1, 2, 3, 4, 5)
        .filter(n -> n % 2 == 0)
        .sum();

System.out.println(sum); // 6
~~~

Meanwhile `Stream<Integer>.filter` accepts `Predicate<? super Integer>`, and processing numbers via `Integer` objects may incur boxing. Do not optimize prematurely before measuring; choose the type based on API semantics and actual data.

**Avoid confusing `Function<T, Boolean>` with `Predicate<T>`:** formally, both can compute a condition. However, `Predicate` has a primitive `boolean` contract, standard `and/or/negate` combinators, and clearly communicates "this is a condition". `Function<T, Boolean>` produces/accepts a nullable `Boolean`, which is usually not a good choice for simple filtering.

## 9. Designing readable and safe predicates

### 9.1. Name according to business rules

Conditions used multiple times should have meaningful names:

~~~java
Predicate<String> hasText =
        text -> text != null && !text.isBlank();

Predicate<String> isCode =
        text -> hasText.test(text) && text.startsWith("CODE-");
~~~

This snippet is for JDK 11+ due to `String.isBlank`. Naming `hasText` and `isCode` makes rules easier to test than a long lambda with many logical operators.

When a condition is reused in multiple places, you can extract it into a `static boolean isCode(String text)` method and use the method reference `YourClass::isCode`, or create a named predicate at the module boundary. It is not necessary to create a class just to hold a short predicate.

### 9.2. Prefer stable behavior, avoid side effects

An ideal predicate answers the same question for the same input without altering system state. Java **does not enforce** pure predicates, but predicates with side effects cause problems:

- In Streams, the invocation count and order can change if the pipeline short-circuits or runs in parallel.
- In `and/or`, the second condition might not be called.
- In repeated loops, mutating source data can make subsequent results differ from previous ones.
- In concurrent processing, reading/writing external mutable state can cause data races.

Example to avoid:

~~~java
int[] counter = {0};
Predicate<String> counted = s -> {
    counter[0]++; // Side effect outside the condition
    return s.length() > 2;
};
~~~

This is an illustrative snippet, not a complete program. The local variable `counter` is effectively final, so the lambda is allowed to mutate the array element; however, this is **not** a good reason to use an array to work around capture constraints. If you need to count matching elements, `stream().filter(predicate).count()` expresses that more clearly. If execution statistics are genuinely needed, design a separate tracking mechanism and consider thread safety.

### 9.3. Handle null by contract

`Predicate<T>` does not forbid `null` by itself: `test(null)` is only safe when the body supports it. Choose and document one of these policies:

- **Allow null**: e.g. `Objects::nonNull`, `Objects::isNull`, `Predicate.isEqual(null)`.
- **Reject null**: the receiving API can check `Objects.requireNonNull` and report a clear error.
- **Filter out null before applying other rules**: `Objects::nonNull` at the start of an `and` chain.

Do not confuse `Predicate`'s ability to accept a reference type `T` with a guarantee that every lambda tolerates `null`.

### 9.4. When you need to know *why* it failed

A predicate only returns `true/false`; it does not explain the reason for failure. For input forms or business logic needing a **list of specific errors**, design named rules paired with messages, or a validation result containing details. Chaining multiple rules with `and` can stop as soon as the first error occurs; if you need to collect **all** errors, actively evaluate each relevant rule according to the business contract.

### 9.5. Checked exceptions

The SAM `Predicate.test(T)` **does not declare checked exceptions**. Therefore a lambda passed to `Predicate` cannot directly let an unhandled `IOException` escape. You can handle the exception inside the lambda, or if business logic requires rules that may throw checked exceptions, design a custom functional interface declaring `throws` explicitly. Do not catch an exception and automatically return `false` if doing so hides I/O or system failures. Unchecked exceptions can still propagate out and should be accounted for in the contract of an API accepting predicates.

## 10. Common mistakes and fixes

1. **Returning a non-boolean type.** `Predicate<String> p = s -> s.length()` is invalid because `int` does not convert to `boolean`. Write a condition like `s -> s.length() > 0`.
2. **Inverting the logic of `removeIf`.** `removeIf(p)` **removes** elements if `p.test` is true; whereas `Stream.filter(p)` **keeps** elements if `p.test` is true.
3. **Not handling null.** `String::isEmpty` or `s -> s.length() > 3` will throw `NullPointerException` when called on null. Place `Objects::nonNull` before chaining `and` if needed.
4. **Relying on predicate side effects.** `and`/`or` short-circuit; Streams also have various optimizations and terminal operations. Do not rely on predicate call counts to update business state.
5. **Confusing `isEmpty` and `isBlank`.** The string `"   "` is not empty, yet is blank according to `String.isBlank()`; determine the exact requirement.
6. **Using APIs for the wrong JDK version.** `Predicate.not` and `String.isBlank` are Java 11+, while `Predicate.test/and/or/negate/isEqual` have existed since Java 8.
7. **Using `==` to compare String contents.** `s -> s == "Java"` compares references, not content equality; use `"Java".equals(s)` or `Predicate.isEqual("Java")`.
8. **Overly long predicate compositions that are hard to verify.** Name small rules, use `and/or/negate` with sensible parentheses/variable extraction, and write tests for boundaries like 0, null, and threshold values.
9. **Treating a predicate as a complete security mechanism.** A condition like `user -> user.isAdmin()` is only a point-in-time check; real authorization also requires data source control, authentication, and policy enforcement at appropriate access points.
10. **Confusing behavior with invocation time.** `Predicate` describes the condition; the API receiving the predicate decides when to call `test`. Do not assume every lambda executes as soon as it is defined.

## 11. Practice exercises

**Exercise 1 — Combine conditions with AND/OR.** Using the list from the example in section 3, create a predicate selecting products that are **in stock or priced under 50**. Print the resulting names and explain why `Cap` is not selected. Reference answer: `[Sach, But, Vo]`.

**Exercise 2 — Invert a condition.** Use `Predicate<String> startsWithA = s -> s.startsWith("A")` and `negate()` to select names not starting with `A`. If the list contains `null`, fix the condition so it does not throw an exception and clearly decide whether null should be kept.

**Exercise 3 — Distinguish two filtering APIs.** From the list `["A", "AB", "ABC"]`, perform (a) `stream().filter(s -> s.length() >= 2)` and (b) `removeIf(s -> s.length() >= 2)` on a separate `ArrayList`. Compare the results and the state of the original collection.

**Exercise 4 — Short-circuiting and call count.** Write two predicates that print messages, then call `a.and(b).test(x)` for a value making `a` return false. Predict which message appears. Repeat with `a.or(b)` when `a` returns true.

**Exercise 5 — Use `IntPredicate`.** With `IntStream.rangeClosed(1, 10)`, use `filter` to take numbers divisible by 3 and then `sum()`. Explain the result from the numbers 3, 6, 9 totaling 18.

## 12. Key takeaways

- `Predicate<T>` represents a **single-input condition on T returning boolean** via `test(T)`; it is a standard functional interface still used in modern Java.
- `and`, `or`, and `negate` let you compose conditions; AND/OR evaluate left-to-right and short-circuit, so order is especially important when null checks are needed.
- `Predicate.isEqual` creates a safe equality condition per `Objects.equals`; `Predicate.not` is a negation method available since Java 11.
- `Stream.filter` keeps matching elements in a pipeline, `Collection.removeIf` removes matching elements from a modifiable collection, and `Optional.filter` keeps or discards the Optional's value.
- For readable and reliable code, name rules, test boundary conditions, limit side effects, choose a clear null policy, and distinguish true/false checks from detailed error-collection mechanisms.
