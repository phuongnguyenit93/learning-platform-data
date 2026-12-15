# Predicate.and, or, negate, and isEqual in Java

## 1. Goal: composing conditions into reusable rules

`java.util.function.Predicate<T>` is a functional interface representing a condition that takes a value of type `T` and returns `boolean`. Its single abstract method is:

~~~java
boolean test(T value);
~~~

Instead of writing one long lambda filled with `&&`, `||`, and `!` operators, we can name each rule and combine them using four important methods:

| API | Kind | Meaning | Java version |
| --- | --- | --- | --- |
| `a.and(b)` | `default` | Both `a` and `b` must be true | Java 8+ |
| `a.or(b)` | `default` | At least `a` or `b` is true | Java 8+ |
| `a.negate()` | `default` | Inverts the result of `a` | Java 8+ |
| `Predicate.isEqual(target)` | `static` | Creates an equality condition against `target` per `Objects.equals` | Java 8+ |

All of these remain used in modern Java. They are useful for list filtering, business rules, simple validation, search, Stream processing, and callbacks.

Key point: these four APIs **create or return predicates**, rather than iterating over data themselves. They describe **how to test**; the condition is only executed when someone calls `test` or an API like `Stream.filter` invokes it.

~~~java
java.util.function.Predicate<Integer> positive = x -> x > 0;
java.util.function.Predicate<Integer> even = x -> x % 2 == 0;

java.util.function.Predicate<Integer> positiveEven =
        positive.and(even);

System.out.println(positiveEven.test(8));  // true
System.out.println(positiveEven.test(7));  // false
System.out.println(positiveEven.test(-4)); // false
~~~

This is an illustrative code snippet inside a method. `positiveEven` is not a fixed boolean; it is a **behavior object** that can test many different values.

## 2. `and`: both conditions must be true

Logically:

~~~text
a.and(b).test(x)  ~  a.test(x) && b.test(x)
~~~

The `~` symbol here only means **equivalence in condition evaluation**, not a Java operator. For `and`:

1. Call `a.test(x)` first.
2. If `a` returns `false`, return `false` immediately, **without calling `b.test(x)`**.
3. If `a` returns `true`, call `b.test(x)` and use `b`'s result.

Truth table:

| `a` | `b` | `a.and(b)` |
| --- | --- | --- |
| `false` | `false` | `false` |
| `false` | `true` | `false` |
| `true` | `false` | `false` |
| `true` | `true` | `true` |

Business example: "the order is **paid and** has a total of 500 or more".

~~~java
Predicate<Order> paid = Order::isPaid;
Predicate<Order> sufficientlyLarge = order -> order.getTotal() >= 500;

Predicate<Order> eligibleForGift = paid.and(sufficientlyLarge);
~~~

This is an **illustrative snippet**: it assumes an `Order` class and `import java.util.function.Predicate`. Name each predicate clearly after its role so readers understand the rule.

An important property is **short-circuiting**: order affects not only performance but also error avoidance. If a predicate can throw an exception or produce a side effect, reversing the order can change behavior. Thus, even though AND is commutative in pure Boolean algebra, `a.and(b)` and `b.and(a)` **do not necessarily have the same observable behavior in a program**.

## 3. `or`: at least one condition is true

Logically:

~~~text
a.or(b).test(x)  ~  a.test(x) || b.test(x)
~~~

Execution rules:

1. Call `a.test(x)` first.
2. If the result is `true`, return `true` immediately, **without calling `b.test(x)`**.
3. Only when `a` returns `false` does Java call `b.test(x)`.

| `a` | `b` | `a.or(b)` |
| --- | --- | --- |
| `false` | `false` | `false` |
| `false` | `true` | `true` |
| `true` | `false` | `true` |
| `true` | `true` | `true` |

Example: "the user is an administrator **or** owns the resource".

~~~java
Predicate<User> admin = User::isAdmin;
Predicate<User> owner = user -> user.getId().equals(resourceOwnerId);

Predicate<User> mayEdit = admin.or(owner);
~~~

This is an illustrative snippet, omitting declarations for `User` and `resourceOwnerId`. Real authorization checks must use trusted authentication data at the policy enforcement point; `Predicate` is a way to express a condition, not a complete authorization mechanism.

`or` short-circuits: if `admin` is true, the `owner` predicate is not called. Do not rely on `owner` to perform mandatory logging or value updates in every case.

## 4. `negate`: inverting an existing condition

`a.negate()` returns a predicate with the opposite result of `a`:

~~~text
a.test(x)           negate().test(x)
true                false
false               true
~~~

Example:

~~~java
Predicate<String> empty = String::isEmpty;
Predicate<String> nonEmpty = empty.negate();

System.out.println(nonEmpty.test("Java")); // true
System.out.println(nonEmpty.test(""));     // false
~~~

When calling `a.negate()`, Java does not mutate the meaning of `a`; it creates a new reusable negated behavior. Therefore `empty.test("")` is still `true` after creating `nonEmpty`.

### Distinguishing `negate()` and `Predicate.not(...)`

`negate()` is an **instance method** available since Java 8:

~~~java
Predicate<String> notEmpty = ((Predicate<String>) String::isEmpty).negate();
~~~

`Predicate.not(predicate)` is a **static method** added in Java 11, convenient when you need to negate a method reference without casting:

~~~java
Predicate<String> nonBlank = Predicate.not(String::isBlank);
~~~

The second example requires JDK 11+ because both `Predicate.not` and `String.isBlank` were introduced in Java 11. They remain modern APIs. On JDK 8, you can assign the method reference to a `Predicate<String>` variable and call `negate()`, while using a custom rule if whitespace checks are needed.

### Negation does not automatically add null handling

~~~java
Predicate<String> shortText = s -> s.length() < 4;
Predicate<String> notShort = shortText.negate();
~~~

If you call `notShort.test(null)`, the original lambda `shortText` still calls `null.length()` and throws `NullPointerException`. `negate()` only inverts the **boolean result if the original predicate finishes normally**; it does not turn a non-null-safe predicate into a null-safe one.

## 5. `Predicate.isEqual(target)`: representing equality comparison

`Predicate.isEqual(targetRef)` creates a predicate answering whether the tested value **equals target** according to `java.util.Objects.equals`. Roughly equivalent to:

~~~java
// Behavior illustration; NOT required to be the internal implementation:
Predicate<String> sameAsJava =
        candidate -> java.util.Objects.equals("Java", candidate);
~~~

Instead of writing that lambda repeatedly:

~~~java
Predicate<String> sameAsJava = Predicate.isEqual("Java");

System.out.println(sameAsJava.test("Java")); // true
System.out.println(sameAsJava.test("java")); // false
System.out.println(sameAsJava.test(null));   // false
~~~

### 5.1. Safe `null` comparison

`Objects.equals(a, b)` returns `true` when both are `null`, `false` when only one is `null`, and if both are non-`null` it uses `a.equals(b)`.

Therefore:

~~~java
Predicate<String> isNull = Predicate.isEqual(null);
Predicate<String> isJava = Predicate.isEqual("Java");

System.out.println(isNull.test(null));  // true
System.out.println(isNull.test("x"));   // false
System.out.println(isJava.test(null));  // false
~~~

When code only needs to detect null, the method references `Objects::isNull` and `Objects::nonNull` are often even clearer. Still, `isEqual(null)` clearly demonstrates the null rule of the `isEqual` API.

### 5.2. Content comparison, not `==`

With `String`, `==` compares **references**; `equals` compares content. Therefore:

~~~java
Predicate<String> expected = Predicate.isEqual("Java");
System.out.println(expected.test(new String("Java"))); // true
~~~

`Predicate.isEqual` does not define what "equal" means for every data type: it relies on the `equals` method of the corresponding type. If a custom class does not override `equals`, the behavior inherited from `Object` typically checks object identity.

### 5.3. `isEqual` is not case-insensitive comparison, deep equality, or "numeric equality"

- `Predicate.isEqual("Java")` **does not** consider `"java"` equal.
- For arrays, `array.equals(otherArray)` does not deeply compare elements; if structural comparison is needed, choose `Arrays.equals` or `Arrays.deepEquals` as appropriate.
- For `BigDecimal`, `equals` checks both value and scale; `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` is `false`. When numeric equality is required, `compareTo(...) == 0` is usually more appropriate.

Examples using custom predicates:

~~~java
Predicate<String> javaIgnoreCase =
        s -> s != null && "Java".equalsIgnoreCase(s);

Predicate<java.math.BigDecimal> numericallyOne =
        x -> x != null &&
             x.compareTo(new java.math.BigDecimal("1.00")) == 0;
~~~

These two snippets illustrate that you must choose the **equality definition matching business rules**, rather than mechanically using `isEqual` for every requirement.

### 5.4. Using `isEqual` with generic types

The API is defined as a static generic factory in usage:

~~~java
Predicate<String> sameName = Predicate.isEqual("An");
Predicate<Integer> isTen = Predicate.isEqual(10);
~~~

The target type lets the compiler infer the type. `isEqual` is not limited to `String` or numbers; any object with a suitable `equals` contract can serve as the target. The parameter name `targetRef` emphasizes that the factory stores a reference to the target value; be careful if the target is a mutable object, as mutating its state can change `equals` behavior in later calls.

## 6. Complete runnable example: filtering products with `and`, `or`, `negate`, `isEqual`

Create the file **PredicateCompositionDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;

public class PredicateCompositionDemo {
    static final class Product {
        private final String name;
        private final int price;
        private final int stock;
        private final String category;

        Product(String name, int price, int stock, String category) {
            this.name = name;
            this.price = price;
            this.stock = stock;
            this.category = category;
        }
    }

    static List<String> namesMatching(
            List<Product> products, Predicate<Product> condition) {
        List<String> result = new ArrayList<>();
        for (Product product : products) {
            if (condition.test(product)) {
                result.add(product.name);
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<Product> products = Arrays.asList(
                new Product("Book", 120, 3, "READ"),
                new Product("Pen", 15, 0, "OFFICE"),
                new Product("Notebook", 115, 8, "OFFICE"),
                new Product("Bag", 250, 0, "TRAVEL"),
                new Product("Marker", 40, 5, "OFFICE"),
                new Product("Gift", 100, 2, "TRAVEL")
        );

        Predicate<Product> inStock = product -> product.stock > 0;
        Predicate<Product> affordable = product -> product.price <= 100;

        Predicate<String> officeCategory = Predicate.isEqual("OFFICE");
        Predicate<Product> isOffice =
                product -> officeCategory.test(product.category);

        // In stock AND (price <= 100 OR in OFFICE category).
        Predicate<Product> highlighted =
                inStock.and(affordable.or(isOffice));

        // In stock AND NOT in OFFICE category.
        Predicate<Product> inStockNonOffice =
                inStock.and(isOffice.negate());

        System.out.println(namesMatching(products, highlighted));
        System.out.println(namesMatching(products, inStockNonOffice));
        System.out.println(officeCategory.test(null));
        System.out.println(Predicate.<String>isEqual(null).test(null));
    }
}
~~~

Compile/run with JDK 17+; all APIs used in this program have been available since Java 8:

~~~bash
javac PredicateCompositionDemo.java
java PredicateCompositionDemo
~~~

Exact output:

~~~text
[Notebook, Marker, Gift]
[Book, Gift]
false
true
~~~

**Explanation:**

- `Book`: in stock, yet price is 120 and not in `OFFICE`, so it does not satisfy `highlighted`. When checking `inStockNonOffice`, Book passes.
- `Pen`: low price and in `OFFICE`, yet out of stock, so both filters involving `inStock` exclude it.
- `Notebook`: price 115 (not `affordable`), yet in `OFFICE` and in stock; thanks to `affordable.or(isOffice)`, it is kept.
- `Bag`: out of stock, so it is excluded early before checking the remaining conditions.
- `Marker`: in stock, price 40, in `OFFICE`; selected by `highlighted`.
- `Gift`: in stock, price 100, not `OFFICE`; selected by both `highlighted` and `inStockNonOffice`.
- `officeCategory.test(null)` is `false`, while `Predicate.isEqual(null).test(null)` is `true`.

The example uses a loop in `namesMatching` to clearly show where `test` is called. In applications, it can be replaced with Stream:

~~~java
// Illustrative snippet inside main of the class above:
List<String> highlightedNames = products.stream()
        .filter(highlighted)
        .map(product -> product.name)
        .collect(java.util.stream.Collectors.toList());
~~~

Here `filter(highlighted)` keeps elements for which `test` returns `true`. Using `Stream.filter` does not alter the semantics of `and/or/negate/isEqual`; it simply organizes the pipeline. With parallel Streams, do not rely on predicate side effects.

## 7. Observable short-circuiting with a real runnable program

To avoid assuming `and`/`or` always invoke both sides, create **PredicateShortCircuitDemo.java**:

~~~java
import java.util.function.Predicate;

public class PredicateShortCircuitDemo {
    public static void main(String[] args) {
        Predicate<String> nonNull = text -> {
            System.out.println("nonNull: " + text);
            return text != null;
        };

        Predicate<String> lengthAtLeastFour = text -> {
            System.out.println("length: " + text);
            return text.length() >= 4;
        };

        Predicate<String> startsWithJ = text -> {
            System.out.println("prefix: " + text);
            return text.startsWith("J");
        };

        Predicate<String> safe =
                nonNull.and(lengthAtLeastFour).and(startsWithJ);

        System.out.println("null=" + safe.test(null));
        System.out.println("Go=" + safe.test("Go"));
        System.out.println("Java=" + safe.test("Java"));

        Predicate<Integer> isZero = number -> {
            System.out.println("check zero");
            return number == 0;
        };
        Predicate<Integer> positive = number -> {
            System.out.println("check positive");
            return number > 0;
        };

        System.out.println("or0=" + isZero.or(positive).test(0));
        System.out.println("or3=" + isZero.or(positive).test(3));

        Predicate<String> isJava = Predicate.isEqual("Java");
        System.out.println("notJava=" + isJava.negate().test("Kotlin"));
    }
}
~~~

Run:

~~~bash
javac PredicateShortCircuitDemo.java
java PredicateShortCircuitDemo
~~~

**Exact stdout:**

~~~text
nonNull: null
null=false
nonNull: Go
length: Go
Go=false
nonNull: Java
length: Java
prefix: Java
Java=true
check zero
or0=true
check zero
check positive
or3=true
notJava=true
~~~

Explanation:

1. With `null`, `nonNull` returns `false`; `lengthAtLeastFour` and `startsWithJ` do not run. Hence there is no `NullPointerException`.
2. With `"Go"`, `nonNull` is true, but length does not reach 4; `startsWithJ` does not run.
3. With `"Java"`, all three predicates are checked in order.
4. `isZero.or(positive)` on `0` stops immediately when `isZero` is true, so `check positive` is not printed. On `3`, `isZero` is false so `positive` is called.
5. `isJava.negate()` returns `true` for `"Kotlin"`. `isEqual` does not need a separate `test` step to create its negation.

The `println` calls inside predicates **serve purely to learn invocation order**. When writing production rules, avoid side effects and do not depend on `test` invocation counts.

## 8. Combining multiple conditions: grouping, order, and De Morgan's laws

### 8.1. Each call creates a new composition layer

Java's `&&` and `||` operators have precedence rules, whereas `Predicate` chains are **method calls**. For example:

~~~java
Predicate<T> rule1 = a.and(b.or(c)); // a && (b || c)
Predicate<T> rule2 = a.and(b).or(c); // (a && b) || c
~~~

These two lines are **illustrative snippets using previously declared `Predicate<T>` variables `a`, `b`, `c`**, and do not compile standalone without context. They express two different logics. When requirements are complex, prefer named intermediate variables:

~~~java
Predicate<T> oneOfAlternatives = b.or(c);
Predicate<T> combined = a.and(oneOfAlternatives);
~~~

Keeping grouping via variables makes reviewing business requirements easier when a predicate has multiple branches.

### 8.2. De Morgan's laws

In pure Boolean logic:

~~~text
!(A && B) = (!A || !B)
!(A || B) = (!A && !B)
~~~

Applied to predicates:

~~~java
Predicate<T> notBoth = a.and(b).negate();
Predicate<T> eitherFails = a.negate().or(b.negate());

Predicate<T> neither = a.or(b).negate();
Predicate<T> bothFail = a.negate().and(b.negate());
~~~

These are **illustrative snippets** requiring `T` and valid `a`, `b`. For predicates that are **pure, terminate normally, and have no side effects**, these pairs produce the same Boolean result.

However, if a predicate has side effects, depends on time, or may throw exceptions, examine the exact runtime execution conditions before substituting formulas. Treating expressions as mathematically equivalent does not allow ignoring the runtime contracts of the methods.

### 8.3. Do not confuse negating the whole expression with negating one branch

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> notPositiveAndEven =
        positive.and(even).negate();

Predicate<Integer> notPositiveButEven =
        positive.negate().and(even);
~~~

These two conditions differ:

- `positive.and(even).negate()`: **not** a positive even number; `-3`, `3`, and `0` all satisfy it.
- `positive.negate().and(even)`: a **non-positive and even** number; `0` and `-2` satisfy it, while `3` does not.

Clear naming and boundary tests prevent accidentally inverting the wrong scope of a logical expression.

## 9. Null safety when composing Predicates

### 9.1. Check input values before calling methods

This is a common bug:

~~~java
Predicate<String> atLeastFour = s -> s.length() >= 4;
atLeastFour.test(null); // Throws NullPointerException
~~~

A safe way to use `and` when you want to reject null:

~~~java
Predicate<String> valid =
        ((Predicate<String>) java.util.Objects::nonNull)
                .and(s -> s.length() >= 4);
~~~

`valid.test(null)` will return `false` without calling `length()`. Another, more readable way to express it:

~~~java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> atLeastFour = s -> s.length() >= 4;
Predicate<String> valid = nonNull.and(atLeastFour);
~~~

Do not reverse this to `atLeastFour.and(nonNull)`: the first predicate would call `length()` before checking null.

With `or`, you can express "null or empty string":

~~~java
Predicate<String> isNull = java.util.Objects::isNull;
Predicate<String> isEmpty = String::isEmpty;
Predicate<String> absent = isNull.or(isEmpty);
~~~

`absent.test(null)` returns `true` because `isNull` is true, so `isEmpty` does not run. Note that `isEmpty` only checks for length 0, not whitespace-only strings; for Unicode whitespace, explicitly define the desired criterion, such as `String.isBlank` from Java 11.

### 9.2. Null predicate argument vs. null input data

A custom predicate *may* tolerate `test(null)` if its body explicitly handles it. However, for the `other` argument of `and` and `or`, Java requires a **non-null** predicate:

~~~java
Predicate<String> a = s -> s != null;
a.and(null); // Throws NullPointerException immediately upon composition
a.or(null);  // Same
~~~

This snippet intentionally illustrates a runtime error. `negate()` takes no arguments, so passing a null `other` does not arise. Meanwhile `Predicate.isEqual(null)` is **completely valid**: here `null` is the *target value to compare against*, not a predicate to invoke.

**Remember three distinct cases:**

- `predicate.test(null)`: may return true/false or throw an exception depending on the predicate body.
- `predicate.and(null)` and `predicate.or(null)`: invalid, throwing `NullPointerException` when composing.
- `Predicate.isEqual(null)`: valid, creating a predicate that tests whether input is null.

## 10. Designing stable rules in applications

### 10.1. Name according to business meaning

Names like `hasPermission`, `withinBudget`, `validEmailFormat` (once criteria are well-defined), and `isActive` are easier to understand than chaining 5 calls to `and`, `or`, `negate` inline. For rules reused in multiple places, extract a method with a clear responsibility:

~~~java
static boolean containsKeyword(String text) {
    return text != null && text.contains("Java");
}
~~~

This snippet belongs inside a class. When appropriate, use the method reference `YourClass::containsKeyword`; target typing converts it to `Predicate<String>`.

### 10.2. Prefer pure predicates

`a.and(b)` and `a.or(b)` short-circuit. `Stream.filter`, `anyMatch`, `allMatch`, and `noneMatch` may evaluate the predicate over different subsets of elements and stop early. In parallel Streams, actual callback order can also vary. Therefore:

- Avoid mutating `List`, `Map`, external counters, or calling side-effecting APIs inside `test`.
- Never use `test` to perform a mandatory action, because that logic branch might not be called.
- If auditing/tracing is needed, design recording independently and specify its execution point rather than hiding side effects inside a filter predicate.
- Predicates may be called multiple times with the same value; if the data source is mutable, results can change between invocations.

### 10.3. Avoid assuming `isEqual` snapshots an immutable object

`Predicate.isEqual(target)` keeps a reference to the passed target object. If a mutable object changes, `equals` results can change. If you need a condition **stable at creation time**, use immutable data (such as `String`, an immutable record with immutable components, or a genuinely immutable copy as required). **Do not** merely mark a reference `final` and assume the object's internal state is locked.

### 10.4. Limitations of Predicate

`Predicate<T>` has SAM `boolean test(T)`, declaring no checked exceptions. If condition logic can raise `IOException` or other checked exceptions, handle errors properly inside the lambda or define a custom functional interface with an appropriate `throws` clause; do not blindly turn system errors into `false` if doing so masks failures.

Predicate only answers "true/false". When validation needs explanatory messages, multiple simultaneous errors, or distinguishing bad input from infrastructure failure, use a rich result type instead of cramming everything into a `boolean`.

## 11. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Assuming `and/or` always calls both sides | Both short-circuit | Do not put mandatory logic in the right-hand side |
| Calling `length()` before checking null | Causes NPE on null data | Put `Objects::nonNull` on the left of `and` |
| Mistaking `negate()` for mutating the original predicate | It creates a new negated predicate | Store the new predicate in a variable if needed |
| Treating `isEqual` as `==` | `isEqual` uses `Objects.equals` | Use the proper equality definition |
| Using `isEqual` for case-insensitive comparison | `String.equals` is case-sensitive | Create a predicate using `equalsIgnoreCase` with null check |
| Using `isEqual` to compare `BigDecimal` numbers with different scales | `BigDecimal.equals` checks scale too | Consider `compareTo(...) == 0` if appropriate |
| Writing `a.and(b).or(c)` when intending `a.and(b.or(c))` | Different logical grouping | Use clearly named intermediate variables |
| Passing `null` to `and` or `or` | `other` parameter must be non-null | Validate predicate sources before combining |
| Using mutable state to count inside a predicate | Side effects depend on invocation count and order | Use a terminal operation or separate statistics mechanism |
| Thinking `isEqual(null)` is an error | `null` is a valid target | Use `Objects::isNull` if more readable |

## 12. Practice exercises

**Exercise 1 — Deduce the outputs.** Given:

~~~java
Predicate<Integer> a = x -> x > 10;
Predicate<Integer> b = x -> x % 2 == 0;

Predicate<Integer> first = a.and(b);
Predicate<Integer> second = a.or(b);
Predicate<Integer> third = a.and(b).negate();
~~~

Compute the three results when passing `8`, `11`, and `12`. Reference table:

| Value | `first` | `second` | `third` |
| --- | --- | --- | --- |
| `8` | `false` | `true` | `true` |
| `11` | `false` | `true` | `true` |
| `12` | `true` | `true` | `false` |

The lines above belong in a method that has imported `Predicate`.

**Exercise 2 — Null-safe.** Create a predicate allowing a string only if it is non-null, non-empty, and at most 8 characters long. Combine conditions using `and`, test with `null`, `""`, `"Java"`, `"JavaLanguage"`, and explain the placement of the `nonNull` check.

**Exercise 3 — `isEqual` or custom comparison?** Write two predicates: one checking `"OPEN"` exactly, one accepting `"open"` case-insensitively. Then test `null` input. Explain why the two rules cannot use `Predicate.isEqual("OPEN")` identically.

**Exercise 4 — Grouping.** Given three conditions `vip`, `paid`, `eligibleRegion`, express the rule "VIP customer or paid, and in a supported region" using a clearly named intermediate variable. Compare with `vip.or(paid.and(eligibleRegion))` using an example set of values where the two expressions differ.

**Exercise 5 — Observe short-circuiting.** Create `a` and `b` that print messages each time they are invoked. Run `a.and(b)` with `a=false` and `a.or(b)` with `a=true`. Predict stdout before running; afterward remove the side effects while keeping the conditions.

**Exercise 6 — List filtering rules.** Using `Predicate.isEqual("OFFICE")`, `and`, `or`, and `negate`, build three criteria for the list in section 6: (a) in stock and in OFFICE, (b) affordable or in OFFICE, (c) not in OFFICE. Verify the element order in the output, and explain why `Pen` can appear in criterion (b) yet not in criterion (a).

## 13. Summary

- **`and`** is short-circuiting AND: if the left side is false, the right side does not run.
- **`or`** is short-circuiting OR: if the left side is true, the right side does not run.
- **`negate`** creates a predicate with the inverted result; it does not mutate the original predicate and does not automatically add null safety.
- **`Predicate.isEqual(target)`** checks equality per `Objects.equals`; `target=null` is valid. This is equality under the `equals` contract, not `==` reference comparison, case-insensitive comparison, or deep equality.
- When composing rules, pay attention to **order**, **expression grouping**, **null**, **side effects**, and potential exceptions. These methods remain core building blocks for writing conditions in modern Java.
