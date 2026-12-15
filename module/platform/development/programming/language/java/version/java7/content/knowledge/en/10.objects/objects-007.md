# Comparator-Based Comparison Using `Objects.compare` in Java

## 1. Use case and objectives

When comparing two Java objects according to a **custom ordering rule**, such as products by price and then by code, we commonly define a `Comparator<T>`. The `java.util.Objects` utility class provides the `compare` method to compare two references using that comparator, **with one important optimization exception**: if the two references are **identical** (`a == b`), the result is always `0` **without calling the comparator**.

General syntax:

~~~java
int result = Objects.compare(left, right, comparator);
~~~

The snippet above illustrates the call, assuming `left`, `right`, and `comparator` are already declared with compatible types.

The `Objects.compare` method has been available since **Java 7** and **is still supported in modern Java**. This lesson uses JDK 21, `record`, and modern `Comparator` APIs to illustrate idiomatic current usage; no older JDK or legacy APIs are needed.

**After this lesson, you should be able to:**

- Accurately explain the `a == b` branch and when `Comparator.compare` is actually invoked.
- Interpret the sign of the comparison result; do not assume a comparator must return strictly `-1`, `0`, or `1`.
- Create comparators from properties using `Comparator.comparingInt`, `comparing`, and `thenComparing`.
- Distinguish `Objects.compare`'s `null` handling from the `null` policies provided by `Comparator.nullsFirst` / `nullsLast`.
- Avoid confusing `compare(...) == 0` with `Objects.equals(...)` or `a == b`.
- Avoid comparators with side effects, ordering contract violations, or integer overflow from subtracting two values.

## 2. Signature and meaning of each parameter

API declaration in `java.util.Objects`:

~~~java
public static <T> int compare(
        T a,
        T b,
        Comparator<? super T> c)
~~~

This is an **illustrative API signature**, not standalone code; `Comparator` belongs to `java.util`.

| Component | Meaning |
| --- | --- |
| `T` | Type of the two objects to compare |
| `a` | First object |
| `b` | Second object |
| `Comparator<? super T> c` | Ordering rule for `T` or a supertype of `T` |
| Returned `int` | Negative, zero, or positive to represent order |

`Comparator<? super T>` uses a **contravariant** wildcard in a consumer position: a comparator accepting a supertype can also compare objects of type `T`. For example, a `Comparator<CharSequence>` can be used for two `String` objects because `String implements CharSequence`.

The result is interpreted by its sign:

| Result | Interpretation according to comparator `c` |
| --- | --- |
| `result < 0` | `a` comes **before** `b` |
| `result == 0` | `a` and `b` are **equivalent in comparison order** |
| `result > 0` | `a` comes **after** `b` |

Not every comparator returns strictly `-1` or `1`. For instance, `String.compareTo` can return negative/positive numbers with larger magnitudes; `Objects.compare` **does not normalize the sign**. When a normalized sign is needed for logging or testing, use `Integer.signum(result)`; do not write logic that only checks `result == -1`.

## 3. Core rule: check **same reference** before calling the comparator

The semantics of `Objects.compare(a, b, c)` are equivalent to:

~~~java
// Pseudocode describing behavior, not redeclaring Objects.compare:
return (a == b) ? 0 : c.compare(a, b);
~~~

Points to understand:

1. `a == b` on object references checks **same reference**, without calling `equals`.
2. If the same reference, returns `0` **immediately**; `c.compare(...)` is not invoked.
3. If different references, delegates to `c.compare(a, b)` and returns **the exact `int` value** returned by the comparator.
4. It does not invent a natural order, pick a fallback comparator, or automatically apply `nullsFirst` or `nullsLast`.
5. If references differ and `c` is `null`, the call fails with `NullPointerException`; if the same reference, the comparator branch does not execute.

### 3.1. Why is `Objects.equals` different from `Objects.compare`?

~~~java
boolean sameValue = Objects.equals(a, b);
int order = Objects.compare(a, b, comparator);
~~~

These are two illustrative snippets with existing variables:

- `Objects.equals(a, b)` returns a **boolean**, comparing via `equals` (handling `null`).
- `Objects.compare(a, b, comparator)` returns an **int expressing order**, depending on the comparator when `a != b`.
- `Objects.compare(...) == 0` means **equivalent under the comparator** (or same reference); it does **not necessarily** mean `a.equals(b)` is true.
- If two objects are equal under `equals` yet are **two distinct instances**, `Objects.compare` **still calls the comparator**.

For example, two products with different codes but the same price can have `compareByPrice(x, y) == 0` while `x.equals(y) == false`. Conversely, a standard consistent comparator returns 0 for the same instance; `Objects.compare` optimizes that case without using `equals` to decide the branch.

### 3.2. A comparator with side effects is a design not to rely on

Because `Objects.compare(x, x, comparator)` **skips** the comparator, do not place critical business logic in `compare` side effects such as incrementing a transaction counter, writing mandatory audit logs, or mutating data. In a well-behaved comparator, comparison must express a stable ordering rule independent of how many times it is invoked.

This is also important when using `List.sort` or `TreeSet`: algorithms may call the comparator multiple times according to their internal strategy; call count is not part of a business contract.

## 4. Building meaningful comparators with modern APIs

Suppose we have a product data type:

~~~java
record Item(String code, String label, int price) {}
~~~

This is an **illustrative record declaration**, available in modern Java (records became a stable feature in Java 16). For products with `int price`, ordering by ascending price and then ascending code is expressed as:

~~~java
Comparator<Item> byPriceThenCode = Comparator
        .comparingInt(Item::price)
        .thenComparing(Item::code);
~~~

This snippet requires `import java.util.Comparator` and sits in a scope where `Item` is declared. Rules:

- `Comparator.comparingInt(Item::price)` compares the `int price` property without creating an overflow-prone subtraction-based comparator.
- `thenComparing(Item::code)` only uses the code when the price comparison returns 0.
- If `code` can be `null`, the default form above can fail; see the `null` handling section.
- The right ordering depends on business rules: ascending price, descending price, case-insensitive code, or other rules must all be stated explicitly.

Direct usage:

~~~java
int compared = Objects.compare(first, second, byPriceThenCode);
~~~

If you need to **sort an entire collection**, pass the comparator directly to the sorting API:

~~~java
items.sort(byPriceThenCode);
~~~

`Objects.compare` is appropriate when you need the comparison result for **a single pair of objects**. It does not replace `Comparator`, nor is it a new sorting mechanism; `List.sort` already accepts a `Comparator` directly.

### 4.1. Common comparators

| Requirement | Example | Meaning |
| --- | --- | --- |
| Ascending integers | `Comparator.comparingInt(Item::price)` | Avoids direct subtraction |
| Primary and secondary criteria | `comparingInt(...).thenComparing(...)` | Tie-breaker when prior criterion compares equal |
| Case-insensitive strings | `Comparator.comparing(Item::label, String.CASE_INSENSITIVE_ORDER)` | Uses a dedicated comparator for the key |
| Descending order | `byPriceThenCode.reversed()` | Reverses **the entire** chained order |
| `null` object values last | `Comparator.nullsLast(byPriceThenCode)` | Handles null objects before comparing keys |
| Nullable `label` key | `Comparator.comparing(Item::label, Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))` | Handles null **key**, not null Item |

The snippets in the table are **illustrative expressions**. `Comparator.comparing(...)`, `thenComparing(...)`, `nullsLast(...)`, and `reversed()` have existed since Java 8 and remain valid APIs on modern JDKs.

**Reversal distinction:** Calling `byPriceThenCode.reversed()` reverses both price and code in the comparison chain. If you only want descending price with ascending code, compose a descending-price comparator with an ascending-code comparator instead of reversing the entire combined comparator.

## 5. Complete Java 21 program with practical scenarios

Create the file `src/main/java/demo/ObjectsCompareExample.java`:

~~~java
package demo;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

public final class ObjectsCompareExample {
    private ObjectsCompareExample() {}

    record Item(String code, String label, int price) {}

    static int sign(int result) {
        return Integer.signum(result);
    }

    public static void main(String[] args) {
        Item pen = new Item("A", "Pen", 20);
        Item book = new Item("B", "Book", 50);
        Item ruler = new Item("C", "Ruler", 20);

        Comparator<Item> byPriceThenCode = Comparator
                .comparingInt(Item::price)
                .thenComparing(Item::code);

        System.out.println("pen-book=" + sign(Objects.compare(pen, book, byPriceThenCode)));
        System.out.println("ruler-pen=" + sign(Objects.compare(ruler, pen, byPriceThenCode)));
        System.out.println("pen-pen=" + sign(Objects.compare(pen, pen, byPriceThenCode)));

        List<Item> sorted = new ArrayList<>(List.of(book, ruler, pen));
        sorted.sort(byPriceThenCode);
        System.out.println("sorted=" + sorted.stream().map(Item::code).toList());

        Comparator<Item> nullsLast = Comparator.nullsLast(byPriceThenCode);
        System.out.println("null-pen=" + sign(Objects.compare(null, pen, nullsLast)));
        System.out.println("pen-null=" + sign(Objects.compare(pen, null, nullsLast)));
        System.out.println("null-null=" + Objects.compare(null, null, byPriceThenCode));

        AtomicInteger calls = new AtomicInteger();
        Comparator<Item> counted = (left, right) -> {
            calls.incrementAndGet();
            return Integer.compare(left.price(), right.price());
        };
        Objects.compare(pen, pen, counted);
        System.out.println("same-calls=" + calls.get());
        Objects.compare(pen, book, counted);
        System.out.println("distinct-calls=" + calls.get());
        Item penCopy = new Item("A", "Pen", 20);
        System.out.println("equals-not-same=" + (pen.equals(penCopy) && pen != penCopy));
        Objects.compare(pen, penCopy, counted);
        System.out.println("equal-copy-calls=" + calls.get());

        Comparator<Item> byNullableLabel = Comparator.comparing(
                Item::label, Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER));
        Item withoutLabel = new Item("Z", null, 99);
        System.out.println("null-key=" + sign(
                Objects.compare(pen, withoutLabel, byNullableLabel)));

        try {
            Objects.compare(pen, null, byPriceThenCode);
        } catch (NullPointerException ex) {
            System.out.println("no-null-policy=NullPointerException");
        }
        try {
            Objects.compare(pen, book, null);
        } catch (NullPointerException ex) {
            System.out.println("missing-comparator=NullPointerException");
        }
        System.out.println("same-null-comparator=" + Objects.compare(pen, pen, null));

        int broken = Integer.MIN_VALUE - Integer.MAX_VALUE;
        System.out.println("subtraction-sign=" + sign(broken));
        System.out.println("compare-sign=" + sign(Integer.compare(
                Integer.MIN_VALUE, Integer.MAX_VALUE)));
    }
}
~~~

From the directory containing `src/`, use JDK 21 or a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/ObjectsCompareExample.java
java -cp out demo.ObjectsCompareExample
~~~

**Exact stdout** (tested):

~~~text
pen-book=-1
ruler-pen=1
pen-pen=0
sorted=[A, C, B]
null-pen=1
pen-null=-1
null-null=0
same-calls=0
distinct-calls=1
equals-not-same=true
equal-copy-calls=2
null-key=-1
no-null-policy=NullPointerException
missing-comparator=NullPointerException
same-null-comparator=0
subtraction-sign=1
compare-sign=-1
~~~

### Detailed explanation

**(1) `pen-book=-1`:** price 20 is less than 50, so `pen` comes before `book`. In the output, `sign(...)` normalizes the result to `-1`; it does not claim every comparator literally returns `-1`.

**(2) `ruler-pen=1`:** both prices are 20, so `thenComparing(Item::code)` compares `"C"` against `"A"`; `ruler` comes after `pen`.

**(3) `pen-pen=0`:** same reference, so `Objects.compare` returns 0 immediately without calling the comparator.

**(4) `sorted=[A, C, B]`:** `List.sort(byPriceThenCode)` sorts the elements by price and code. When sorting a list, there is no need to manually loop over `Objects.compare`.

**(5) `null-pen=1`, `pen-null=-1`:** `Comparator.nullsLast(byPriceThenCode)` itself places `null` objects at the end. `Objects.compare` simply delegates to the comparator when the two references differ.

**(6) `null-null=0`:** both variables are `null`, so `a == b` is true. `Objects.compare(null, null, byPriceThenCode)` returns 0 without calling `byPriceThenCode`, even though that comparator has no built-in null handling.

**(7) `same-calls=0`, `distinct-calls=1`:** the illustrative comparator has a counter solely to verify **invocations**. When both arguments point to the same `pen`, the comparator does not run. When comparing `pen` with `book`, it runs once. **Do not** use a comparator with similar side effects as a business condition in production.

**(8) `equals-not-same=true`, `equal-copy-calls=2`:** `penCopy` and `pen` are two records with identical contents so `equals` returns true, yet `pen != penCopy`. Because the references differ, `Objects.compare` still invokes the comparator; the total call count rises to 2. This is an important distinction between **same reference** and **equal value**.

**(9) `null-key=-1`:** the `withoutLabel` object is **non-null**, but its `label` is null. The second comparator uses `Comparator.nullsLast(...)` for **the label property**, making `"Pen"` come before `null`. This is a **null key** policy, distinct from handling a **null object**.

**(10) `no-null-policy=NullPointerException`:** `Objects.compare(pen, null, byPriceThenCode)` invokes a comparator that does not support null and throws an error. `Objects.compare` itself **does not guarantee null-safety** for two objects with different references.

**(11) `missing-comparator=NullPointerException`:** `pen != book` so Java must invoke `c.compare(...)`, yet `c` is null.

**(12) `same-null-comparator=0`:** even though `c` is null, the `pen == pen` branch returns 0 before using the comparator. This is a **behavioral detail**, not a reason to pass a null comparator in real code.

**(13) `subtraction-sign=1` vs `compare-sign=-1`:** the expression `Integer.MIN_VALUE - Integer.MAX_VALUE` overflows `int` and produces the **wrong** sign if used in a comparator. `Integer.compare` avoids this bug.

## 6. Handling `null`: null objects and null properties are two different layers

A common mistake is assuming that merely calling `Objects.compare` makes every null comparison safe. In practice:

| Call | Behavior |
| --- | --- |
| `Objects.compare(x, x, c)` | Returns 0 due to same reference |
| `Objects.compare(null, null, c)` | Returns 0, does not call `c` |
| `Objects.compare(null, x, c)` | Calls `c.compare(null, x)`; depends on whether `c` supports null |
| `Objects.compare(x, null, c)` | Calls `c.compare(x, null)`; depends on whether `c` supports null |
| `Objects.compare(x, y, null)` with `x != y` | Throws `NullPointerException` |
| `Objects.compare(x, x, null)` | Returns 0 due to same-reference branch; **discouraged** |

### 6.1. Placing null objects first or last

~~~java
Comparator<Item> nullFirst =
        Comparator.nullsFirst(byPriceThenCode);

Comparator<Item> nullLast =
        Comparator.nullsLast(byPriceThenCode);
~~~

These two lines are **illustrative code** requiring the `Item` type and `byPriceThenCode` variable. These comparators apply the rule to **the entire `Item` parameter** before delegating to the underlying comparator.

`nullsFirst` orders null lower than non-null; `nullsLast` orders null higher than non-null. Both return 0 if **both objects are null**. When neither is null, the original comparator determines the order.

### 6.2. Placing null **within a property** last

If `Item` has a nullable `label`:

~~~java
Comparator<Item> labelOrder = Comparator.comparing(
        Item::label,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER));
~~~

This is **illustrative code**. When `Item` is non-null but `Item.label()` is null, the comparator still handles the key. However, if **`Item` itself is null**, calling `Item::label` will throw `NullPointerException`. To support both levels, wrap it:

~~~java
Comparator<Item> safeForBothLevels =
        Comparator.nullsLast(labelOrder);
~~~

Therefore, explicitly ask: *"Can null occur on the object being compared, on the extracted property, or both?"* and wrap the comparator at the right layer. `Objects.compare` only optimizes the case where both references are identical.

## 7. Distinguishing `Objects.compare`, `Comparator.compare`, `Comparable.compareTo`, and `Objects.equals`

| API | Returns | Rule | Key difference |
| --- | --- | --- | --- |
| `Objects.compare(a,b,c)` | `int` | If `a == b` returns 0; otherwise uses `c.compare` | Skips comparator for same reference |
| `c.compare(a,b)` | `int` | Follows logic of `c` | **Always enters** comparator call if invoked directly |
| `a.compareTo(b)` | `int` | Natural order implemented by type `a` via `Comparable` | Only for types with natural ordering; depends on implementation's null policy |
| `Objects.equals(a,b)` | `boolean` | Equality comparison via `equals`, null-safe | **Does not** tell less-than/greater-than |

`Objects.compare` fits when the ordering rule is supplied externally, without forcing the domain model to implement `Comparable`. If there are multiple sort criteria (price, name, code), use `Comparator` to decouple policy from data.

### 7.1. Comparing equal to 0 is not synonymous with equal under `equals`

~~~java
Comparator<Item> byPrice = Comparator.comparingInt(Item::price);

Item one = new Item("A", "Pen", 20);
Item two = new Item("C", "Ruler", 20);

// byPrice.compare(one, two) == 0, yet one.equals(two) == false.
~~~

This is an illustrative snippet in a context with `Item` and `Comparator`. The price comparator considers two products priced at 20 equivalent in **price order**, whereas record `equals` inspects all record value components and considers them different.

In `TreeSet` / `TreeMap` structures, the comparator determines **which keys are treated as order-duplicates** via a 0 result. If a price comparator only looks at `price`, two products with different codes but the same price will be treated as occupying the same ordering slot in a `TreeSet`. Comparator design must match the collection's uniqueness semantics.

### 7.2. Proper comparator contract

A comparator used in sorting must maintain:

- **Antisymmetry (sign symmetry):** the sign of `compare(a,b)` is the opposite sign of `compare(b,a)`.
- **Transitivity:** if `a > b` and `b > c`, then `a > c`.
- **Equivalence consistency:** if `compare(a,b) == 0`, then when compared against any third element `z`, the ordering signs of `a` and `b` must agree.

Do not write a comparator that returns random values, depends on time, or mutates data during comparison. `Objects.compare` cannot rescue a contract-violating comparator, except on the same-reference branch returning 0. With `List.sort`, an inconsistent comparator can also produce wrong results or cause the sorting algorithm to report a comparator contract error.

## 8. Overflow warning when writing integer comparators manually

The following short code is **unsafe**:

~~~java
Comparator<Item> brokenByPrice =
        (left, right) -> left.price() - right.price();
~~~

Reason: `int` subtraction can **overflow**. For example, `Integer.MIN_VALUE - Integer.MAX_VALUE` yields a positive number after overflow, even though the first number is smaller than the second. This can break antisymmetry and transitivity, making sorting unreliable.

The right way:

~~~java
Comparator<Item> safeByPrice =
        Comparator.comparingInt(Item::price);

// Or explicit form:
Comparator<Item> safeByPrice2 =
        (left, right) -> Integer.compare(left.price(), right.price());
~~~

These are illustrative expressions, not a standalone runnable file. `Comparator.comparingLong(...)` and `Long.compare(...)` are the corresponding options for `long`; `Comparator.comparingDouble(...)` handles `double` per standard rules. Do not hand-write subtraction and cast to compare large numbers, especially when the domain includes extreme min/max values.

## 9. Generics and supertype comparators

`Comparator<? super T>` does not require the comparator to be declared strictly with `T`. For example, a `Comparator<CharSequence>` can compare `String` values by length:

~~~java
Comparator<CharSequence> byLength =
        Comparator.comparingInt(CharSequence::length);

int result = Objects.compare("aa", "bbbb", byLength);
System.out.println(Integer.signum(result)); // -1
~~~

This is an **illustrative snippet** requiring `Comparator` and `Objects` imports and placed in a suitable execution context. `String` is a subtype of `CharSequence`, so a comparator consuming `CharSequence` can accept two strings.

Do not use raw `Comparator` or unchecked casts merely to bypass generic constraints; if the compiler reports two types cannot be compared, define a comparator with a type parameter accurately reflecting the set of objects it handles.

## 10. Choosing the right API by purpose

| Situation | What to use | Why |
| --- | --- | --- |
| Compare one pair of objects with an external rule | `Objects.compare(a, b, c)` | Single call, includes reference-identity shortcut |
| Want comparator invoked even when references are identical | `c.compare(a, b)` | No skip branch (but do not rely on side effects) |
| Sort a list | `list.sort(c)` | API takes comparator directly |
| Compare keys across multiple levels | `comparingInt(...).thenComparing(...)` | Clearly expresses primary/secondary order |
| Entire object can be null | `Comparator.nullsFirst(c)` or `nullsLast(c)` | Null policy at object level |
| Extracted property can be null | `Comparator.comparing(key, Comparator.nullsLast(keyC))` | Null policy at key level |
| Only want to know if two values are equal | `Objects.equals(a, b)` | Returns `boolean` instead of order |
| Compare `int` or `long` | `Integer.compare` / `Long.compare` / `comparingInt` / `comparingLong` | Prevents overflow |
| Need natural order of a type | `Comparable.compareTo` or `Comparator.naturalOrder()` | Fits natural ordering if type supports it |
| Data may require uniqueness by key | Comparator reflecting **identity or unique key** | Prevents `TreeSet` from treating distinct records as duplicates |

**Performance note:** the `a == b` branch can avoid one comparator invocation, but do not assume `Objects.compare` is always faster or mandatory everywhere. Prioritize clear intent, contract-compliant comparators, and benchmark when real performance issues arise.

## 11. Common mistakes

**Mistake 1: "`Objects.compare` is automatically null-safe like `Objects.equals`."**

False. Only the case where **both arguments are the same reference** (including both null) returns 0 before calling the comparator. When one side is null and the other is non-null, a null-supporting comparator is required.

**Mistake 2: "`compare(a,b) == 0` means `a.equals(b)`."**

Not necessarily. A comparator may intentionally inspect only price, length, case-insensitive name, or a sub-key. `TreeSet` and `TreeMap` use the comparator's result to determine ordering relations and order-based uniqueness.

**Mistake 3: "Comparators always return `-1`/`0`/`1`."**

False. The contract requires a negative/zero/positive **sign**, not specific magnitudes. When one of those three values is needed for logging, use `Integer.signum`.

**Mistake 4: "Passing a null comparator still works because it sometimes returns 0."**

No. Same references can mask the bug due to the shortcut. For two different references, it throws `NullPointerException`. Pass a valid comparator.

**Mistake 5: "A null-safe property comparator automatically handles a null outer object."**

No. `Comparator.comparing(Item::label, nullsLast(...))` only handles a null `label` when `Item` is non-null. If `Item` itself can also be null, wrap an outer `Comparator.nullsLast(...)` around it.

**Mistake 6: "Subtracting two numbers is a standard comparator."**

Unsafe due to overflow. `Integer.compare`, `Long.compare`, and `comparingInt` are concise and accurate.

**Mistake 7: "Using `Objects.compare` to sort is better than passing `Comparator` directly."**

Unnecessary. `List.sort` already understands comparators; `Objects.compare` is suited for **comparing a single pair** under a specific rule.

## 12. Self-practice and answers

**Question 1.** What does `Objects.compare(x, x, null)` return? Should a null comparator be passed?

**Answer:** Returns `0` due to the same reference, yet a null comparator **should not** be passed; with two different references, the method will try to invoke `compare` on null and hit `NullPointerException`.

**Question 2.** What does `Objects.compare(null, null, Comparator.naturalOrder())` return? Why?

**Answer:** Returns `0` before invoking the comparator. `Comparator.naturalOrder()` itself does not support null, but in this case it never runs.

**Question 3.** With `Comparator.comparingInt(Item::price)`, two `Item`s with different codes but the same price return 0. Should they be treated as the same product?

**Answer:** Not necessarily. This comparator only examines price, so a 0 result only indicates equivalence in price order. If used in a `TreeSet` and distinct-code products must be preserved, add a tie-breaker such as `thenComparing(Item::code)`.

**Question 4.** To push both `null` objects and `Item.label() == null` to the end of a list, at which layers must the comparator be wrapped?

**Answer:** Use `Comparator.nullsLast(...)` to handle **the label key** inside `Comparator.comparing(...)`, then wrap the entire `Item` comparator in `Comparator.nullsLast(...)` to handle **null objects**.

**Question 5.** If `x` and `y` are two separate instances yet `x.equals(y) == true`, does `Objects.compare(x, y, c)` skip `c`?

**Answer:** No. The shortcut only checks `x == y`. Since the references differ, the comparator still runs and determines the return value.

**Question 6.** Why is the comparator `(a,b) -> a.price() - b.price()` unsafe?

**Answer:** Integer subtraction can overflow, yielding the wrong sign. Use `Integer.compare` or `Comparator.comparingInt` instead.

**Question 7.** To sort an entire `List<Item>`, should you call `Objects.compare` on pairs in a manual loop or use `items.sort(comparator)`?

**Answer:** Use `items.sort(comparator)`. It is the official sorting API; `Objects.compare` only returns the comparison result of a single pair.

## 13. Checklist and official documentation

- [ ] Remember the exact formula: `a == b ? 0 : c.compare(a, b)`.
- [ ] Understand `==` is **reference identity**; `equals` has different semantics.
- [ ] Only interpret the **sign** of a comparator result; do not require strictly `-1` or `1`.
- [ ] Pass a non-null comparator; do not rely on the shortcut branch to hide bugs.
- [ ] Design null policies for **object** and **key** at two separate layers when needed.
- [ ] Use `comparingInt` / `Integer.compare` to avoid overflow.
- [ ] If tie-breakers are needed, chain `thenComparing` according to the sorting goal.
- [ ] Ensure the comparator provides a stable, transitive, sign-symmetric order; avoid side effects.
- [ ] With `TreeSet` / `TreeMap`, consider the impact of `compare == 0` on uniqueness.
- [ ] When sorting collections, prefer passing the comparator directly to `sort`.
- [ ] Compile Java 21 examples with `javac --release 21 -Xlint:all` and verify full stdout.

**Official documentation that still applies:**

- [Javadoc Java SE 21 — `Objects.compare`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html#compare(T,T,java.util.Comparator)): rule returning 0 for identical references and delegating to `Comparator.compare`.
- [Javadoc Java SE 21 — `Comparator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Comparator.html): ordering rules, `comparing`, `comparingInt`, `thenComparing`, `nullsFirst`, and `nullsLast`.
- [Javadoc Java SE 21 — `Objects.equals`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html#equals(java.lang.Object,java.lang.Object)): equality comparison, handling null.
- [Javadoc Java SE 21 — `List.sort`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#sort(java.util.Comparator)): sorting a List with a comparator.
- [Javadoc Java SE 21 — `Integer.compare`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Integer.html#compare(int,int)): comparing integers without overflow-prone subtraction.

**Conclusion:** `Objects.compare` is a compact bridge between two objects and an existing `Comparator`, with the special rule **identical references return 0 without calling the comparator**. Define stable comparators, make null policies explicit, avoid confusing ordering results with `equals`, and use sorting APIs directly when working with entire collections. These guidelines remain suitable for modern JDKs and do not depend on legacy APIs.