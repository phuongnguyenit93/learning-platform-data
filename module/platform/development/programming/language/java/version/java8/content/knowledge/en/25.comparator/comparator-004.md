# Comparator.naturalOrder, reverseOrder, and reversed

## 1. Purpose: controlling comparison order

In Java, `Comparator<T>` describes **how to compare two values of type `T`**. A comparator returns a negative number, `0`, or a positive number when the left element precedes, is equivalent to, or follows the right element under the defined order. Since Java 8, `Comparator` provides three especially convenient APIs:

- **`Comparator.naturalOrder()`**: returns a comparator that orders `Comparable` objects in **ascending natural order**, such as `1,2,3` or the lexicographical order defined by `String.compareTo`.
- **`Comparator.reverseOrder()`**: returns a comparator that orders `Comparable` objects in the **reverse of natural order**, such as `3,2,1`.
- **`someComparator.reversed()`**: takes an **existing comparator** and returns a comparator representing the **reverse ordering** of that comparator itself, even when it is a multi-field rule rather than natural order.

All three APIs are supported in modern Java. The scope of this lesson is **comparison semantics and choosing sort orderings**, not sort algorithm optimization.

Intuitive example:

```java
List<Integer> nums = new ArrayList<>(Arrays.asList(4, 1, 3, 2));
nums.sort(Comparator.naturalOrder());
// nums = [1, 2, 3, 4]

nums.sort(Comparator.reverseOrder());
// nums = [4, 3, 2, 1]
```

This is an **illustrative code snippet inside a method**, requiring `java.util.*` imports. `List.sort` mutates the list directly. Section 6 contains a standalone compilable/runnable program whose stdout output has been verified.

## 2. How `Comparable` and natural order work

### 2.1. A type must have a natural order to use `naturalOrder`

`Comparator.naturalOrder()` has a generic signature along the lines of:

```java
<T extends Comparable<? super T>> Comparator<T> naturalOrder()
```

It delegates to the natural comparison contract of `Comparable` objects. Common classes that already implement `Comparable` include `Integer`, `Long`, `String`, `BigDecimal`, `LocalDate`, and many other value types. For a custom `Employee` class that does **not** implement `Comparable`, `employees.sort(Comparator.naturalOrder())` will not type-check; in that case, use `Comparator.comparing(...)` or `comparingInt(...)` to define ordering by a business field.

Example:

```java
Comparator<Integer> byNumber = Comparator.naturalOrder();
Comparator<String> byText = Comparator.naturalOrder();
Comparator<LocalDate> byDate = Comparator.naturalOrder();
```

This is a snippet requiring `java.util.Comparator` and `java.time.LocalDate`. `naturalOrder` **does not infer** that a business object should be sorted by name, score, or creation date.

### 2.2. Natural means the ordering defined by the **type**

- `Integer.compareTo`: ascending integer order.
- `LocalDate.compareTo`: earliest date to latest date.
- `String.compareTo`: lexicographical order by **UTF-16 code unit** values in the string, case-sensitive; **not automatically** Vietnamese linguistic sorting.
- `BigDecimal.compareTo`: compares by **numerical value**, so `1.0` and `1.00` may be treated as equivalent even though `BigDecimal.equals` returns `false`. This is particularly important for `TreeSet`/`TreeMap`.

If the requirement is linguistic text sorting, use `Collator` with an appropriate `Locale` after testing normalization rules; do not treat `String.compareTo` as a universal linguistic collation algorithm.

### 2.3. Meaning of the number returned by a comparator

`Comparator.compare(a,b)` requires:

```text
< 0  : a precedes b
  0  : a and b are equivalent according to this comparator
> 0  : a follows b
```

Returning exactly `-1`, `0`, or `1` is not required. The contract also requires sign antisymmetry, transitivity, and consistency when two elements are treated as equivalent. A comparator violating its contract can cause mis-sorting or `IllegalArgumentException: Comparison method violates its general contract!` in certain scenarios.

**Do not** use raw subtraction `a - b` to compare arbitrary integers: subtraction can overflow `int` and invert the sign incorrectly. Use `Integer.compare(a,b)` or `Comparator.naturalOrder()`. To reverse order, use `reversed()` instead of writing `-compare(a,b)` manually (if compare can return `Integer.MIN_VALUE`, negating it also overflows).

## 3. `Comparator.naturalOrder()`: smallest to largest

Common usage:

```java
Comparator<Integer> ascending = Comparator.naturalOrder();

List<Integer> numbers = new ArrayList<>(
    Arrays.asList(6, 2, 4, 1));
numbers.sort(ascending);
// [1, 2, 4, 6]
```

You can pass the comparator directly to APIs accepting `Comparator`:

```java
Arrays.sort(integerArray, Comparator.naturalOrder());
list.sort(Comparator.naturalOrder());
stream.sorted(Comparator.naturalOrder());
new TreeSet<Integer>(Comparator.naturalOrder());
new TreeMap<Integer, String>(Comparator.naturalOrder());
```

These lines **illustrate signatures/call sites**, not a standalone program: `integerArray` of type `Integer[]`, `list`, `stream`, and imports must be defined beforehand. `Arrays.sort(int[], Comparator)` **does not exist** because primitive `int[]` arrays use separate sort overloads; when a comparator is needed, use reference type `Integer[]` or a suitable structure. With `IntStream`, `sorted()` sorts ascending as primitives; for descending order, a different approach is needed, such as boxing or manipulating a primitive array depending on performance requirements.

`List.sort` and `Arrays.sort` operate directly on the source structure, whereas `Stream.sorted(comparator)` is an **intermediate operation** returning a new stream; sorting occurs when a terminal operation runs and does not mutate the original list simply because `sorted` was called.

### 3.1. Natural order for strings is not simple "alphabetical order"

```java
List<String> words = new ArrayList<>(
    Arrays.asList("java", "API", "stream", "Go"));
words.sort(Comparator.naturalOrder());
// [API, Go, java, stream]
```

The result is based on `String.compareTo`, so Latin uppercase and lowercase letters reside in different ordering ranges. If business rules want to ignore case, a separate comparator like `String.CASE_INSENSITIVE_ORDER` is needed, keeping in mind that two strings unequal under `equals` will have `compare == 0`.

## 4. `Comparator.reverseOrder()`: reversing **natural** order

Declaration form:

```java
<T extends Comparable<? super T>> Comparator<T> reverseOrder()
```

`Comparator.reverseOrder()` creates a comparator that compares in the opposite direction of `Comparable.compareTo`. It does not take another comparator as an argument; it assumes elements have a **natural order**.

```java
List<String> words = new ArrayList<>(
    Arrays.asList("java", "API", "stream", "Go"));
words.sort(Comparator.reverseOrder());
// [stream, java, Go, API]
```

In terms of **comparison ordering** for the same non-null `Comparable` values, these two options are equivalent:

```java
Comparator<String> a = Comparator.reverseOrder();
Comparator<String> b = Comparator.<String>naturalOrder().reversed();
```

This is **equivalence in ordering**, with no guarantee that `a == b` or `a.equals(b)`. If the input is a type without `Comparable` that has a custom comparator, obtain that **custom comparator** and call `reversed()`; `reverseOrder()` cannot automatically reverse a custom rule.

### 4.1. Do not confuse with `Collections.reverse(list)`

`Collections.reverse(list)` **reverses the current positional order of elements in the list**, without comparing them again:

```java
List<Integer> values = new ArrayList<>(Arrays.asList(3, 1, 2));
Collections.reverse(values);
// [2, 1, 3], not descending order [3, 2, 1]
```

By contrast, `values.sort(Comparator.reverseOrder())` actually sorts them into `[3, 2, 1]`. Reversing a list can be treated as reversing the sort direction only when the list **is already sorted** in the appropriate order and there are no secondary stability requirements for equivalent elements.

## 5. `Comparator.reversed()`: reversing an **existing** comparator

`reversed()` is a **default method** on `Comparator<T>`:

```java
Comparator<T> reversed()
```

It returns a comparator interpreting the order **in reverse of the original comparator**. This means reversing the entire rule represented, without automatically knowing "which field matters" to the application.

Example sorting employees by score:

```java
Comparator<Employee> byScoreAscending =
    Comparator.comparingInt(Employee::score);

Comparator<Employee> byScoreDescending =
    byScoreAscending.reversed();
```

This snippet assumes an `Employee` class with an `int score()` method as in Section 6's example. `Employee implements Comparable` is not required because `comparingInt` already knows how to extract the numeric key.

### 5.1. Reversing a multi-level composite comparator

Suppose you want **score descending, name ascending**. Written as:

```java
Comparator<Employee> byScoreDescNameAsc =
    Comparator.comparingInt(Employee::score)
        .reversed()
        .thenComparing(Employee::name);
```

`reversed()` is placed **before** `thenComparing`, so only the initial score comparator is reversed. If two employees have the same score, names are compared **ascending** by natural order.

Meanwhile:

```java
Comparator<Employee> bothDescending =
    Comparator.comparingInt(Employee::score)
        .thenComparing(Employee::name)
        .reversed();
```

`reversed()` is placed **after** `thenComparing`, so the **entire composite comparator** is reversed: score descending, and when scores match, **name descending**. This is an important distinction during code review.

| Rule | Expression | Order within same-score group |
| --- | --- | --- |
| Score asc, name asc | `comparingInt(score).thenComparing(name)` | Name asc |
| Score desc, name asc | `comparingInt(score).reversed().thenComparing(name)` | Name asc |
| Score desc, name desc | `comparingInt(score).thenComparing(name).reversed()` | Name desc |
| Score asc, name desc | `comparingInt(score).thenComparing(comparing(name).reversed())` | Name desc |

The expressions in the table are **abbreviated notation**; complete Java code with appropriate class/type names appears in Section 6. For key extractors needing to avoid boxing, `comparingInt`, `comparingLong`, and `comparingDouble` are useful, though optimize only after ensuring business ordering is right.

### 5.2. Reversing twice and comparing comparators

`cmp.reversed().reversed()` **imposes the same comparison order** as `cmp`. However, do not deduce that the two comparator objects are identical by reference or `equals`. A Comparator's purpose is to describe an ordering relation; inspect sort results or `compare` signs when verifying behavior.

Note: `reversed()` returns a new comparator per the API contract, though it is not required to allocate a physically distinct instance on every call; never use object identity in business logic.

## 6. Complete Java program: three methods and multi-criteria ordering

The following class is a standalone runnable program using **only Java 8-compatible APIs**. The example tests integers, strings, multi-level comparators, `null`, and the effect of a comparator on `TreeSet`.

Create file **ComparatorDirectionsDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.TreeSet;

public class ComparatorDirectionsDemo {
    static final class Employee {
        private final String name;
        private final int score;

        Employee(String name, int score) {
            this.name = name;
            this.score = score;
        }

        String name() {
            return name;
        }

        int score() {
            return score;
        }

        @Override
        public String toString() {
            return name + ":" + score;
        }
    }

    public static void main(String[] args) {
        List<Integer> numbers =
            Arrays.asList(4, 1, 3, 2);

        List<Integer> asc = new ArrayList<>(numbers);
        asc.sort(Comparator.naturalOrder());

        List<Integer> desc = new ArrayList<>(numbers);
        desc.sort(Comparator.reverseOrder());

        List<Integer> reversed = new ArrayList<>(numbers);
        reversed.sort(Comparator.<Integer>naturalOrder().reversed());

        System.out.println("Natural: " + asc);
        System.out.println("Reverse: " + desc);
        System.out.println("Reversed natural: " + reversed);

        List<String> words =
            Arrays.asList("java", "API", "stream", "Go");
        List<String> naturalWords = new ArrayList<>(words);
        naturalWords.sort(Comparator.naturalOrder());
        List<String> reverseWords = new ArrayList<>(words);
        reverseWords.sort(Comparator.reverseOrder());

        System.out.println("Words natural: " + naturalWords);
        System.out.println("Words reverse: " + reverseWords);

        List<Employee> employees = Arrays.asList(
            new Employee("Lan", 90),
            new Employee("Binh", 90),
            new Employee("An", 95),
            new Employee("Hoa", 88)
        );

        Comparator<Employee> descScoreAscName =
            Comparator.comparingInt(Employee::score)
                .reversed()
                .thenComparing(Employee::name);

        Comparator<Employee> reverseWhole =
            Comparator.comparingInt(Employee::score)
                .thenComparing(Employee::name)
                .reversed();

        List<Employee> mixed = new ArrayList<>(employees);
        mixed.sort(descScoreAscName);
        List<Employee> allReverse = new ArrayList<>(employees);
        allReverse.sort(reverseWhole);

        System.out.println("Score desc, name asc: " + mixed);
        System.out.println("Reverse whole chain: " + allReverse);

        List<String> withNull =
            Arrays.asList("Java", null, "SQL", "API");
        List<String> nullLast = new ArrayList<>(withNull);
        nullLast.sort(Comparator.nullsLast(
            Comparator.naturalOrder()));
        List<String> nullLastDesc =
            new ArrayList<>(withNull);
        nullLastDesc.sort(Comparator.nullsLast(
            Comparator.reverseOrder()));
        List<String> reverseNullPolicy =
            new ArrayList<>(withNull);
        reverseNullPolicy.sort(Comparator.<String>nullsLast(
            Comparator.naturalOrder()).reversed());

        System.out.println("Null last asc: " + nullLast);
        System.out.println("Null last desc: " + nullLastDesc);
        System.out.println("Reversed null policy: " + reverseNullPolicy);

        TreeSet<Employee> byScoreOnly =
            new TreeSet<>(Comparator.comparingInt(Employee::score));
        byScoreOnly.addAll(employees);
        System.out.println("TreeSet score-only size: "
            + byScoreOnly.size());

        int smallestByReverse = numbers.stream()
            .max(Comparator.reverseOrder())
            .orElseThrow(IllegalStateException::new);
        System.out.println("Max(reverseOrder): " + smallestByReverse);
    }
}
```

Compile and run in the directory containing the file:

```bash
javac -encoding UTF-8 ComparatorDirectionsDemo.java
java ComparatorDirectionsDemo
```

**Exact stdout:**

```text
Natural: [1, 2, 3, 4]
Reverse: [4, 3, 2, 1]
Reversed natural: [4, 3, 2, 1]
Words natural: [API, Go, java, stream]
Words reverse: [stream, java, Go, API]
Score desc, name asc: [An:95, Binh:90, Lan:90, Hoa:88]
Reverse whole chain: [An:95, Lan:90, Binh:90, Hoa:88]
Null last asc: [API, Java, SQL, null]
Null last desc: [SQL, Java, API, null]
Reversed null policy: [null, SQL, Java, API]
TreeSet score-only size: 3
Max(reverseOrder): 1
```

**Explanation:**

1. For the same sequence `[4,1,3,2]`, `naturalOrder` sorts ascending; `reverseOrder` and `naturalOrder().reversed()` yield the same descending order.
2. `String.compareTo` is case-sensitive; hence `API`, `Go` precede `java`, `stream` in natural order.
3. For score `90`, `Binh` precedes `Lan` when **only score is reversed and ascending name is chained**; however, `Lan` precedes `Binh` when **the entire comparison chain is reversed**.
4. `nullsLast(naturalOrder())` puts null at the end and sorts non-null strings ascending. `nullsLast(reverseOrder())` keeps null at the end while sorting other strings descending.
5. Calling `reversed()` on a comparator **already wrapped with `nullsLast`** reverses the **entire ordering relation**, moving null to the **front**.
6. `TreeSet` uses `compare(a,b)==0` to determine element equivalence; when comparing only by `score`, `Binh:90` and `Lan:90` are treated as one group, so the size is only 3. This can be a data-loss bug if the application uses score comparison for identity.
7. `Stream.max(comparator)` selects the maximum element **according to the passed comparator**. When using `reverseOrder` for numbers, the "largest according to the comparator" is `1`, the smallest element in natural order.

## 7. `null` and combining it with order reversal

`Comparator.naturalOrder()` and `Comparator.reverseOrder()` do not permit comparing `null`; sorting a list containing `null` with those two comparators can throw `NullPointerException`. If null is valid data, specify the null placement rule **explicitly**:

```java
Comparator<String> ascendingNullLast =
    Comparator.nullsLast(Comparator.naturalOrder());

Comparator<String> descendingNullLast =
    Comparator.nullsLast(Comparator.reverseOrder());

Comparator<String> descendingNullFirst =
    Comparator.nullsFirst(Comparator.reverseOrder());
```

`nullsFirst` and `nullsLast` return comparators capable of handling outer nulls; `Comparator.nullsLast(Comparator.naturalOrder())` **does not alter** how non-null values are compared.

**Method ordering trap:**

```java
Comparator<String> a = Comparator.nullsLast(
    Comparator.<String>naturalOrder().reversed()
); // null stays last

Comparator<String> b = Comparator.<String>nullsLast(
    Comparator.naturalOrder()
).reversed(); // null moves to the front
```

In `a`, the **inner** comparator is reversed before wrapping with the null-last policy; in `b`, the **entire** wrapped comparator is reversed. Both are valid, but they have opposite meanings.

If business rules forbid `null`, validate and fail on input rather than arbitrarily placing null first or last; choosing a null policy is a domain decision.

## 8. Relationship with `List.sort`, `Stream.sorted`, and sorted structures

### 8.1. `List.sort` mutates the list; `Stream.sorted` does not

```java
List<Integer> original = Arrays.asList(3, 1, 2);

List<Integer> sortedCopy = original.stream()
    .sorted(Comparator.reverseOrder())
    .collect(Collectors.toList());
// sortedCopy = [3, 2, 1]
// original is still [3, 1, 2]
```

This snippet requires importing `Arrays`, `List`, `Comparator`, and `Collectors`. `Stream.sorted` is an intermediate operation, while `collect` produces the result list. Depending on the pipeline, using a stream adds overhead; if the goal is simply to reorder an existing list, `list.sort(comparator)` is more direct.

### 8.2. Stability of sorting

`List.sort` is a **stable** sort by contract: elements considered equal by the comparator (returning `0`) retain their initial relative order. `Stream.sorted` is also stable **for ordered streams**; for unordered streams there is no such guarantee.

For example, when sorting only by `score`, two employees with equal scores keep their input order under `List.sort`; however, if business rules require a deterministic name order in all cases, adding `thenComparing(Employee::name)` is clearer than relying on uncertain input order.

### 8.3. `TreeSet` and `TreeMap` treat `compare(a,b)==0` as the same key

This distinction can affect **data**, not merely display:

```java
Comparator<Employee> byScoreOnly =
    Comparator.comparingInt(Employee::score);

Set<Employee> employeesByScore = new TreeSet<>(byScoreOnly);
```

When two different employees have the same score, `TreeSet` may retain only one element per the comparator. `TreeMap` also uses the comparator to determine key equivalence. To distinguish all employees, you need a tie-breaker using a **stable unique ID**, and you should consider the comparator's relation to `equals` to avoid violating expectations of `Set`/`Map` interfaces.

Conceptual example:

```java
Comparator<Employee> byScoreThenUniqueId =
    Comparator.comparingInt(Employee::score)
        .thenComparing(Employee::id);
```

This snippet illustrates a design **with a dedicated `id()` method**, not the `Employee` class from Section 6's program (which only has `name()` and `score()`). When an identifying key is needed, the real Employee model must have an immutable ID and corresponding accessor method.

## 9. Rules for choosing the right API for the requirement

| Business requirement | Prefer | Reason |
| --- | --- | --- |
| Numbers, dates, strings in ascending natural order | `Comparator.naturalOrder()` | Relies on the value's own `Comparable`. |
| Numbers, dates, strings in descending natural order | `Comparator.reverseOrder()` | Directly reverses natural order. |
| Custom business type, by a field | `Comparator.comparing(...)` / `comparingInt(...)` | Avoids needing `Comparable` on the whole object. |
| Reverse the order of a custom comparator | `existingComparator.reversed()` | Reverses the exact existing comparison relation. |
| Score descending, name ascending | `comparingInt(score).reversed().thenComparing(name)` | Reverses only the score criterion. |
| Score descending, name descending | `comparingInt(score).thenComparing(name).reversed()` | Reverses the entire comparator chain. |
| Nulls last, non-null values descending | `Comparator.nullsLast(Comparator.reverseOrder())` | Preserves the null-last policy. |
| Reverse existing list element order without sorting | `Collections.reverse(list)` | Swaps positions without comparing. |
| Keep original list intact, produce sorted result | `list.stream().sorted(cmp).collect(...)` | Does not mutate the source list. |
| Use comparator as key ordering for set/map | `TreeSet`/`TreeMap` with explicit tie-breaker comparator | Avoids unintentionally treating distinct objects as duplicate keys. |

Quick decision tree:

```text
Does the data have a natural order to use?
  |
  +-- Yes, ascending  -> naturalOrder()
  |
  +-- Yes, descending -> reverseOrder()
  |
  +-- No, or custom rule
        |
        +-- build field comparator: comparing()/comparingInt()...
        |
        +-- want to reverse a built rule: comparator.reversed()
```

## 10. Common mistakes to avoid

### 10.1. Placing `reversed()` in the wrong spot

```java
// Score descending, name ascending:
Comparator<Employee> desired =
    Comparator.comparingInt(Employee::score)
        .reversed()
        .thenComparing(Employee::name);

// Score descending, name descending:
Comparator<Employee> different =
    Comparator.comparingInt(Employee::score)
        .thenComparing(Employee::name)
        .reversed();
```

Neither expression has a "syntax error"; the bug is **wrong business logic**. Test with data containing at least two elements **tied on the primary criterion** to observe the difference.

### 10.2. Using `reverseOrder()` with a non-`Comparable` type

`Comparator.reverseOrder()` is suitable only for types with a natural order. If `Employee` does not implement `Comparable<Employee>`, build a comparator:

```java
Comparator<Employee> byScoreDescending =
    Comparator.comparingInt(Employee::score).reversed();
```

This avoids turning every business class into `Comparable` just to support a single UI screen.

### 10.3. Comparing by subtraction and naive sign negation

```java
Comparator<Integer> wrong = (a, b) -> b - a; // can overflow
Comparator<Integer> safe = Comparator.reverseOrder();

// When using primitive int in a custom comparator:
Comparator<Integer> safeToo = (a, b) -> Integer.compare(b, a);
```

A comparator return value can be a large negative number (down to `Integer.MIN_VALUE`); using `-cmp.compare(a,b)` is not overflow-safe. `reversed()` is the clear tool for inverting a relation.

### 10.4. Confusing `Comparator.reverseOrder` with "reversing a list"

Do not use `Collections.reverse` as a substitute for sorting when the list is not yet sorted. `reverse` only flips existing positions.

### 10.5. Failing to define null handling

When nulls exist, `naturalOrder`/`reverseOrder` cannot be used directly. Choosing `nullsFirst`/`nullsLast` must reflect business policy; placing `reversed` outside a null wrapper also reverses the null policy.

### 10.6. Comparator inconsistent with `equals` in sorted maps/sets

For example, a comparator comparing only by string length: two different strings of equal length are treated as the same key in `TreeSet`. Add a tie-breaker or design keys properly; do not treat this as merely a display issue.

### 10.7. Assuming `max(reverseOrder())` still finds the natural maximum

`max(cmp)` selects the **largest element under cmp's ordering**. When the comparator is reversed, the maximum under the comparator is the **minimum under natural order**. If the goal is the ordinary largest number, use `max(Comparator.naturalOrder())` or `IntStream.max()`.

### 10.8. Treating natural order as a locale rule

`String.compareTo` has no contract to sort Vietnamese alphabetically. If the product requires language-specific string sorting, use a properly configured `Collator` for that locale and test strings with varying diacritics and cases.

## 11. Self-practice and review

1. **Sequence `[5,1,4]`:** what does `naturalOrder` produce? **Answer:** `[1,4,5]`; `reverseOrder` produces `[5,4,1]`.
2. **An ascending-age comparator:** what order does calling `reversed()` produce? **Answer:** age descending; `Person` does not need to implement `Comparable`.
3. **How does `byAge.reversed().thenComparing(name)` differ from `byAge.thenComparing(name).reversed()`?** **Answer:** both have age descending; the first has name ascending when ages tie, while the second has name descending.
4. **Where does `Comparator.nullsLast(Comparator.naturalOrder()).reversed()` put null?** **Answer:** at the front, because it reverses the null-handling comparator as well.
5. **Can `Comparator.reverseOrder()` be used directly for a custom class not implementing `Comparable`?** **Answer:** no; create a comparator from a property and call `reversed`.
6. **Why might a `TreeSet` lose an employee if the comparator only checks score?** **Answer:** two employees with the same score have `compare==0` and are treated as equivalent keys/elements.
7. **Does `Collections.reverse` sort `[3,1,2]` into descending order?** **Answer:** no; the result is `[2,1,3]`.
8. **Why avoid `(a,b)->b-a`?** **Answer:** it can overflow and violate ordering; use `Integer.compare(b,a)`.
9. **What is the result of `Stream.max(Comparator.reverseOrder())` on `[4,1,3]`?** **Answer:** `1`.
10. **Can a type whose `compareTo` is inconsistent with `equals` be used with `naturalOrder`?** **Answer:** the comparator can be used, though sorted sets/maps may treat two keys with unequal `equals` as equivalent or vice versa; you must understand the data policy.

## 12. Official API references

These APIs appeared in Java 8 and continue to be maintained in modern Java:

- [`Comparator` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): `naturalOrder`, `reverseOrder`, `reversed`, `thenComparing`, `nullsFirst`, `nullsLast`, comparison contract, and consistency with `equals`.
- [`Comparable` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html): natural ordering defined by the type itself.
- [`List.sort` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): in-place, stable sort.
- [`Stream.sorted` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): comparator-based sorting on Streams, stability rules by encounter order.
- [`TreeSet` and `TreeMap` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html): set/map structures ordered by comparator, key deduplication via `compare==0`.
- [`Collator` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Collator.html): locale-sensitive string comparison when needed.
