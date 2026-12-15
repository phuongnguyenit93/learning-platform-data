# List.sort with Comparator in Java Collections

`List.sort(Comparator<? super E> c)` sorts **the existing list itself**, according to the order defined by the `Comparator`. This is a default method on `List` introduced in Java 8 and remains supported in modern Java. The sort is **stable**: two elements considered equal by the comparator (`compare(a,b)==0`) retain their relative order from before the sort.

`List.sort` does not create a new list and does not return a new list; it returns `void`. The list must be **modifiable**, meaning it supports replacing elements; it is not required to support adding or removing elements. If you only want a sorted result while preserving the source order, create a copy or use `Stream.sorted` and collect the result.

This article focuses on using `List.sort` with `Comparator`: ascending/descending sorting, multi-criteria sorting, stability, null values, list mutability, the comparison contract, common mistakes, and standalone runnable Java examples. The content strictly uses rules and APIs **still applicable today**; the main examples use APIs available since Java 8 and run on JDK 17+.

## 1. `List.sort` Syntax and Natural Ordering

~~~java
void sort(Comparator<? super E> comparator)
~~~

`E` is the element type of the list. When a non-null comparator is passed, Java uses the comparator's `compare` method to determine order. When `null` is passed, Java uses the **natural ordering** of the elements, meaning the elements must implement `Comparable` and be mutually comparable.

~~~java
List<Integer> numbers = new ArrayList<>(
    Arrays.asList(4, 1, 3, 2)
);
numbers.sort(Comparator.naturalOrder());
// [1, 2, 3, 4]

numbers.sort(Comparator.reverseOrder());
// [4, 3, 2, 1]

numbers.sort(null); // again uses natural ordering
// [1, 2, 3, 4]
~~~

This is an **illustrative** snippet requiring imports for `List`, `ArrayList`, `Arrays`, and `Comparator`. When using `sort(null)`, **`null` is the comparator argument** (meaning use natural order); it does not mean the list can contain null elements and still be sorted.

A custom object type `Employee` does not need to implement `Comparable` if you provide a comparator:

~~~java
employees.sort(
    Comparator.comparingInt(Employee::getAge)
);
~~~

This snippet is not standalone: `employees` and `Employee` are defined in the application (and in the complete example later).

### When Can It Throw an Error?

- `UnsupportedOperationException`: The List does not allow modifying element positions / performing sort.
- `ClassCastException`: Elements are not mutually comparable with the chosen comparator or lack a compatible natural ordering.
- `IllegalArgumentException`: May occur if the implementation detects that the comparator violates its contract, **though not every violation is guaranteed to be detected**.
- `NullPointerException`: May occur when the list contains null elements and the comparator does not support null, or when an internal key extractor/comparator encounters null outside the allowed policy.

If a list contains mixed types that cannot be compared under the comparator (for instance, objects without `Comparable` when calling `sort(null)`), define the criteria and data types properly from the start; do not rely on exceptions to infer ordering.

## 2. The `Comparator.compare(a, b)` Contract

`Comparator<T>` is a **functional interface** with the method:

~~~java
int compare(T a, T b)
~~~

| Return Value | Meaning |
| --- | --- |
| **Negative** number | `a` comes before `b` |
| `0` | `a` and `b` are equal according to the **comparator's criterion** |
| **Positive** number | `a` comes after `b` |

What matters is the **sign (negative/zero/positive)**, not returning exactly -1, 0, or 1. Required rules include:

1. **Antisymmetry in sign**: `compare(a,b)` and `compare(b,a)` must have opposite signs.
2. **Transitivity**: if `a > b` and `b > c`, then `a > c`; likewise for the less-than relation.
3. **Consistency on ties**: if `compare(a,b)==0`, then for any `c`, both `a` and `b` must have the same sign relationship against `c`.
4. **No erratic variation**: do not use randomness, current timestamps, changing external state, I/O with side effects, or mutate the list while the comparator runs.

`Comparator` is not required to return `compare(a,b)==0` if and only if `a.equals(b)`. For example, two employees with different IDs and the same age can be considered equal by an age comparator; `List.sort` still keeps **both elements**. However, with `TreeSet`/`TreeMap`, the comparator is also used to determine key equivalence, which can cause sets/maps to treat distinct objects as the same key. If a comparator is used for sorted sets/maps, consider adding an ID tie-breaker and consistency with `equals`.

## 3. Ascending/Descending Sorting and Safe Numeric Comparisons

### 3.1. Using Lambdas or Method References

~~~java
Comparator<Integer> ascending = Integer::compare;
Comparator<Integer> descending = (a, b) ->
        Integer.compare(b, a);
~~~

Numeric comparisons in Java have explicit methods: `Integer.compare`, `Long.compare`, and `Double.compare`.

**Do not write comparators using subtraction**:

~~~java
// WRONG: (a - b) can overflow int.
Comparator<Integer> wrong = (a, b) -> a - b;
~~~

For example, `Integer.MAX_VALUE - (-1)` overflows `int` into `Integer.MIN_VALUE`, a negative number; the comparator becomes incorrect and may put a larger number before a smaller one. Use `Integer.compare(a,b)` to avoid subtraction overflow. Likewise, do not cast a `long` difference to `int`.

### 3.2. Factory Methods: `comparing` and Primitive Comparisons

~~~java
Comparator<Employee> byName =
    Comparator.comparing(Employee::getName);

Comparator<Employee> byAge =
    Comparator.comparingInt(Employee::getAge);

Comparator<Employee> bySalary =
    Comparator.comparingLong(Employee::getSalary);

Comparator<Product> byRating =
    Comparator.comparingDouble(Product::getRating);
~~~

These are illustrative snippets; `Employee`, `Product`, and their getters belong to a separate program. `comparingInt`/`comparingLong`/`comparingDouble` accept functions extracting primitive attributes, avoiding boxing solely to pass keys through `Integer`/`Long`/`Double`.

`Comparator.naturalOrder()` obtains natural ordering; `Comparator.reverseOrder()` obtains reversed natural ordering. For an existing comparator, `reversed()` reverses that entire comparator:

~~~java
Comparator<Employee> salaryDesc =
    Comparator.comparingLong(Employee::getSalary)
        .reversed();
~~~

### 3.3. Do Not Negate `compare` Manually to Reverse Order

A comparator provided by someone else might return a negative number other than -1, including `Integer.MIN_VALUE`. Using `-comparator.compare(a,b)` cannot turn the smallest negative value into a positive `int`. Use `comparator.reversed()` or swap the two arguments in accordance with the contract.

## 4. Multi-Criteria Sorting with `thenComparing`

Suppose the requirement is **age ascending**, then **name ascending** if ages are equal, then **ID ascending** if names also match:

~~~java
Comparator<Employee> byAgeNameId =
    Comparator.comparingInt(Employee::getAge)
        .thenComparing(Employee::getName)
        .thenComparingInt(Employee::getId);

employees.sort(byAgeNameId);
~~~

`thenComparing` only evaluates the next criterion if the previous criterion returned 0. It avoids manual `if/else` comparison chains and clearly expresses priority.

You can pass a specific comparator for a key:

~~~java
Comparator<Employee> byNameIgnoringCase =
    Comparator.comparing(
        Employee::getName,
        String.CASE_INSENSITIVE_ORDER
    ).thenComparingInt(Employee::getId);
~~~

If two names differ only in letter case, `String.CASE_INSENSITIVE_ORDER` can evaluate them as equal; `thenComparingInt(id)` yields consistent ordering when needed.

### Where `reversed()` Is Placed Determines Which Criteria Are Reversed

**Salary descending, name ascending**:

~~~java
Comparator<Employee> salaryDescNameAsc =
    Comparator.comparingLong(Employee::getSalary)
        .reversed()
        .thenComparing(Employee::getName);
~~~

**Salary descending, name also descending**:

~~~java
Comparator<Employee> salaryDescNameDesc =
    Comparator.comparingLong(Employee::getSalary)
        .thenComparing(Employee::getName)
        .reversed();
~~~

These two comparators are **not equivalent**. Calling `reversed()` at the end reverses **the entire chain of criteria**, not just salary. If each field needs a different direction, pass a dedicated comparator to each `thenComparing` call, clearly matching business requirements.

## 5. Stable Sort: Equal Keys Keep Their Relative Order

`List.sort` has a **stable** contract: if `compare(a,b)==0`, the relative order between `a` and `b` remains the same as before sorting. This is distinct from a comparator specifying how to order every field.

Suppose the initial order is:

~~~text
ID 101: age 25
ID 102: age 30
ID 103: age 25
ID 104: age 28
ID 105: age 30
ID 106: age 25
~~~

After:

~~~java
employees.sort(Comparator.comparingInt(Employee::getAge));
~~~

the ID order is:

~~~text
[101, 103, 106, 104, 102, 105]
~~~

The age-25 group still has IDs in their old order `101 → 103 → 106`, and the age-30 group still has `102 → 105`. **Stable does not mean automatically sorting by name when ages are equal.** If you want names ascending, add `thenComparing(Employee::getName)`; if you want reproducibility on database inputs whose order is not guaranteed, add a tie-breaker such as ID/timestamp per business rules.

Stable sorting can be used to compose multiple intentional sort passes, though a single multi-criteria comparator is usually shorter, easier to test, and avoids redundant work.

## 6. Handling `null` at the Right Layer

There are two different issues: **elements in the list are null** and **the element is non-null, but the sort property is null**.

### 6.1. Null Elements

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("B", null, "A")
);

names.sort(Comparator.nullsFirst(
    Comparator.naturalOrder()
));
// [null, A, B]
~~~

`Comparator.nullsFirst(c)` treats null elements as coming first; `nullsLast(c)` treats null elements as coming last. If null is disallowed by business rules, validate beforehand rather than hiding bad data by pushing nulls to the start or end.

### 6.2. Null Keys / Properties

~~~java
Comparator<Employee> departmentNullsLast =
    Comparator.comparing(
        Employee::getDepartment,
        Comparator.nullsLast(
            String.CASE_INSENSITIVE_ORDER
        )
    ).thenComparing(Employee::getName);
~~~

Here `Employee` itself is non-null, but `getDepartment()` may return null. The null-handling comparator must sit **inside `Comparator.comparing(keyExtractor, keyComparator)`**.

Compare with:

~~~java
Comparator<Employee> employeeNullsLast =
    Comparator.nullsLast(
        Comparator.comparing(Employee::getName)
    );
~~~

This case handles a **null Employee** at the object layer, **not protecting** against a null name on an actual Employee. If both Employee and the getter can be null, handle both layers or reject missing data with validation.

With `String.CASE_INSENSITIVE_ORDER`, `"Java"` and `"java"` may compare as equal even though `String.equals` differs. `List.sort` still keeps both elements; if a secondary order is needed when cases differ, add natural order as a tie-breaker.

## 7. Which Lists Support `sort`?

The list must support **modifying the order of elements**, though it does not need to change the number of elements.

| List Type | Sorts In-Place? | Notes |
| --- | --- | --- |
| `new ArrayList<>(...)` | Yes | Supports adding/removing and replacing positions. |
| `new LinkedList<>(...)` | Yes | Supports modifying positions; implementation cost can differ from ArrayList. |
| `Arrays.asList(...)` | Yes | Fixed-size, but supports replacing elements (`set`). |
| `Collections.unmodifiableList(...)` | No | `sort` typically throws `UnsupportedOperationException`. |
| `List.of(...)` (Java 9+) | No | Unmodifiable; does not support reordering. |
| `List.copyOf(...)` (Java 10+) | No | Unmodifiable. |
| `Stream.toList()` (Java 16+) | No | Returns an unmodifiable list; cannot sort in place. |

**Version note:** `List.of`/`List.copyOf`/`Stream.toList` were introduced after Java 8, but are current APIs and are noted to prevent errors in modern JDK projects. The main example below avoids these methods so it still runs on Java 8.

If you do not know whether a List is modifiable, create an explicit copy:

~~~java
List<String> sorted = new ArrayList<>(source);
sorted.sort(Comparator.naturalOrder());
~~~

The copy preserves **the order of the source List**; this is a *shallow copy*, so if elements are mutable objects, source and sorted can still reference the same objects. Do not assume copying a List deep-copies each element.

With `Collectors.toList()`, the API does not guarantee the List type, mutability, or thread safety of the result. If you specifically need a modifiable List, use `new ArrayList<>(result)` or `Collectors.toCollection(ArrayList::new)`.

## 8. Complete Java Program and Verified Output

Save as **`ListSortComparatorDemo.java`**, compile/run on JDK 17+; every API in the program has existed since Java 8.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class ListSortComparatorDemo {

    static final class Employee {
        private final int id;
        private final String name;
        private final String department;
        private final int age;
        private final long salary;

        Employee(int id, String name, String department,
                 int age, long salary) {
            this.id = id;
            this.name = name;
            this.department = department;
            this.age = age;
            this.salary = salary;
        }

        int getId() {
            return id;
        }

        String getName() {
            return name;
        }

        String getDepartment() {
            return department;
        }

        int getAge() {
            return age;
        }

        long getSalary() {
            return salary;
        }
    }

    private static List<Employee> employees() {
        return new ArrayList<>(Arrays.asList(
                new Employee(101, "Lan", "IT", 25, 1200L),
                new Employee(102, "An", "HR", 30, 1800L),
                new Employee(103, "Binh", "IT", 25, 1600L),
                new Employee(104, "Minh", null, 28, 1500L),
                new Employee(105, "Mai", "HR", 30, 1800L),
                new Employee(106, "An", "IT", 25, 1200L)
        ));
    }

    private static String ids(List<Employee> values) {
        return values.stream()
                .map(e -> Integer.toString(e.getId()))
                .collect(Collectors.joining(", ", "[", "]"));
    }

    public static void main(String[] args) {
        List<Employee> stableAge = employees();
        stableAge.sort(
                Comparator.comparingInt(Employee::getAge));
        System.out.println("stableAge=" + ids(stableAge));

        List<Employee> ageNameId = employees();
        ageNameId.sort(
                Comparator.comparingInt(Employee::getAge)
                        .thenComparing(Employee::getName)
                        .thenComparingInt(Employee::getId));
        System.out.println("ageNameId=" + ids(ageNameId));

        List<Employee> salaryDescNameAsc = employees();
        salaryDescNameAsc.sort(
                Comparator.comparingLong(Employee::getSalary)
                        .reversed()
                        .thenComparing(Employee::getName)
                        .thenComparingInt(Employee::getId));
        System.out.println("salaryDescNameAsc="
                + ids(salaryDescNameAsc));

        List<Employee> departmentNullsLast = employees();
        departmentNullsLast.sort(
                Comparator.comparing(
                        Employee::getDepartment,
                        Comparator.nullsLast(
                                String.CASE_INSENSITIVE_ORDER))
                        .thenComparing(Employee::getName)
                        .thenComparingInt(Employee::getId));
        System.out.println("departmentNullsLast="
                + ids(departmentNullsLast));

        List<String> withNulls = new ArrayList<>(Arrays.asList(
                "bb", null, "aa", null, "cc"));
        withNulls.sort(
                Comparator.nullsFirst(Comparator.naturalOrder()));
        System.out.println("nullsFirst=" + withNulls);

        List<Integer> numbers =
                new ArrayList<>(Arrays.asList(3, 1, 2));
        numbers.sort(null);
        System.out.println("natural=" + numbers);
        Collections.sort(numbers, Comparator.reverseOrder());
        System.out.println("reverse=" + numbers);

        List<String> fixedSize = Arrays.asList("z", "a", "b");
        fixedSize.sort(Comparator.naturalOrder());
        System.out.println("fixedSize=" + fixedSize);

        List<String> readOnly = Collections.unmodifiableList(
                new ArrayList<>(Arrays.asList("b", "a")));
        try {
            readOnly.sort(Comparator.naturalOrder());
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                    "readOnly=UnsupportedOperationException");
        }

        List<String> source =
                new ArrayList<>(Arrays.asList("z", "b", "a"));
        List<String> sortedCopy = source.stream()
                .sorted()
                .collect(Collectors.toList());
        System.out.println("source=" + source);
        System.out.println("sortedCopy=" + sortedCopy);

        int bad = Integer.MAX_VALUE - (-1);
        int good = Integer.compare(Integer.MAX_VALUE, -1);
        System.out.println("subtractionSign="
                + Integer.signum(bad)
                + ", compareSign=" + Integer.signum(good));
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac -encoding UTF-8 ListSortComparatorDemo.java
java ListSortComparatorDemo
~~~

**Deterministic output:**

~~~text
stableAge=[101, 103, 106, 104, 102, 105]
ageNameId=[106, 103, 101, 104, 102, 105]
salaryDescNameAsc=[102, 105, 103, 104, 106, 101]
departmentNullsLast=[102, 105, 106, 103, 101, 104]
nullsFirst=[null, null, aa, bb, cc]
natural=[1, 2, 3]
reverse=[3, 2, 1]
fixedSize=[a, b, z]
readOnly=UnsupportedOperationException
source=[z, b, a]
sortedCopy=[a, b, z]
subtractionSign=-1, compareSign=1
~~~

Explanation:

1. **`stableAge`**: employees aged 25 preserve their original order `101,103,106`; those aged 30 preserve `102,105`.
2. **`ageNameId`**: employees aged 25 are sorted by name `An(106), Binh(103), Lan(101)`. Then age 28, then the age-30 group.
3. **`salaryDescNameAsc`**: salary 1800 comes first, followed by 1600, 1500, and 1200. Within the same salary, names are ascending.
4. **`departmentNullsLast`**: HR then IT, finally null department; within each group, names are ascending.
5. **`nullsFirst`** places null elements at the beginning; element count and the other elements themselves are preserved.
6. **`sort(null)`** on integers uses natural order; `Collections.sort` with the reverse comparator yields descending order.
7. **`Arrays.asList`** is fixed-size yet allows position replacement. Unmodifiable wrappers throw an error on sort.
8. **`Stream.sorted`** does not change the order of `source`, while `sortedCopy` is a separate list.
9. **`Integer.MAX_VALUE - (-1)`** overflows into a negative value, giving the wrong sign. `Integer.compare` returns the correct positive sign.

No assumptions about execution timing or scheduler-dependent output are needed: the program uses no concurrency and all necessary tie-breakers are explicitly specified.

## 9. Comparing `List.sort`, `Collections.sort`, and `Stream.sorted`

| API | Modifies Original List Order? | Return Value | Best Suited For |
| --- | --- | --- | --- |
| `list.sort(comparator)` | **Yes** | `void` | You have a modifiable List and want to sort it directly. |
| `Collections.sort(list, comparator)` | **Yes** | `void` | Equivalent-intent utility, still valid and supported. |
| `stream.sorted(comparator)` | **Does not automatically mutate source** | `Stream<T>` | Wanting to sort in a pipeline and collect a result. |
| `new ArrayList<>(source)` then `sort` | Does not modify source order | Copied `List<T>` | Need to preserve the original List and get a sorted modifiable list. |

`Collections.sort` is not a deprecated API to eliminate; in modern JDK implementations it delegates to `List.sort` to sort the list. Choose whichever form reads clearest in the project.

`Stream.sorted(...)` is an **intermediate** operation; a terminal operation is required to execute and produce a result. For streams with an encounter order, sorting is stable; for unordered sources, stability is not similarly guaranteed. When you must preserve the source, use `sorted` or copy then sort; do not expect `List.sort` to silently create a new List.

## 10. Common Mistakes

### Mistake A: Using Subtraction as a Comparator

~~~java
// Wrong for numbers that can overflow:
Comparator<Employee> bad =
    (a, b) -> a.getAge() - b.getAge();
~~~

Use `Integer.compare`, `Long.compare`, or `Comparator.comparingInt` for safe comparison, avoiding overflow and narrowing casts.

### Mistake B: Reversing the Entire Criteria Chain

~~~java
// Reverses both salary and name, not salary descending and name ascending:
Comparator<Employee> bothDesc =
    Comparator.comparingLong(Employee::getSalary)
        .thenComparing(Employee::getName)
        .reversed();
~~~

Reverse the primary field first and then add secondary criteria if you want different directions.

### Mistake C: Failing to Define Null Handling Explicitly

`Comparator.naturalOrder()` does not handle null elements automatically. `Comparator.nullsLast(comparator)` at the object level does not mean properties of the object are also permitted to be null. Distinguish the two layers or validate invalid data.

### Mistake D: Sorting an Unmodifiable List

~~~java
List<String> unmodifiable = Collections.unmodifiableList(
    Arrays.asList("b", "a")
);
// unmodifiable.sort(Comparator.naturalOrder()); // UOE
~~~

Create `new ArrayList<>(unmodifiable)` before sorting. `Arrays.asList` differs from unmodifiable wrappers: it allows replacing elements, though not changing size.

### Mistake E: Thinking Stable Means Automatic Tie-Breaking

If a comparator uses only `age`, people of the same age retain their initial order; **they are not automatically sorted by name**. Add `thenComparing` if a secondary rule is required.

### Mistake F: Comparator Violating Its Contract

Using randomness or external state that changes between `compare` calls can violate transitivity/consistency. Sorting may throw `IllegalArgumentException` or produce an unreliable order; use a pure, deterministic comparator.

### Mistake G: Confusing `compare==0` with `equals==true`

In a List, elements with the same age but different IDs remain present. In a `TreeSet`, a comparator returning 0 can cause a new element to be treated as a duplicate. When using a comparator in sorted sets/maps, consider IDs, equals, and key equivalence.

### Mistake H: Modifying the List or Sort Keys from Comparator Code

Do not mutate the List or fields that the comparator reads while `List.sort` is running; do not let another thread modify the same List without synchronization. Results may be unstable, throw errors, or violate the contract.

### Mistake I: Expensive or Side-Effecting Key Extractors

`Comparator.comparing(Employee::getName)` may call the getter multiple times per element; the API **does not promise calling it only once**. Do not call DB/network from a getter used during sorting. If keys are expensive to compute, precompute a snapshot/DTO holding the keys before sorting.

### Mistake J: Relying on Unstable Input Order

Stability preserves ties **from the specific input**, but if database rows lack `ORDER BY`, tie order across reads can differ. Add a business ID/timestamp as a tie-breaker for reproducible results.

## 11. Performance and Testing

- For `n` elements and a valid comparator, comparison-based sorting costs roughly `O(n log n)` in the general case. Nearly sorted data may be exploited by the implementation to reduce comparisons, though **no exact number of comparator invocations is guaranteed**.
- `List.sort` is guaranteed **stable**, but business logic should not depend on a specific algorithm (current implementation notes may mention adaptive mergesort/TimSort).
- Different implementations such as `ArrayList` and `LinkedList` have different storage/access costs. `List.sort` may allocate an intermediate array; do not assume `O(1)` auxiliary memory in every case.
- Key extraction cost, locale-aware string comparison, allocations, number of tie-break fields, and actual data affect speed. For large lists, measure CPU/time/memory in the target environment.
- If data does not fit in memory, you may need database-side sorting with `ORDER BY`, pagination, or external sorting; `List.sort` sorts a List resident in the JVM.

**Essential test suite**: empty List, single element, large count, many elements with equal keys, null elements, null keys, mixed-case strings, integers at min/max bounds, multiple criteria with mixed ascending/descending directions, fixed-size List, unmodifiable List, and varying input orders. Verify exact element order, not just List size.

## 12. Pre-Use Checklist

1. Do you need to sort the **original List**, or preserve the source and create a new List?
2. Does the List support replacing positions? `Arrays.asList` does; unmodifiable Lists do not.
3. Are you using natural order or a custom comparator? With `List.sort(null)`, elements must have a compatible `Comparable`.
4. Does the comparator return negative/0/positive signs properly and satisfy antisymmetry, transitivity, and consistency on ties?
5. Have you avoided `a - b` and used `Integer.compare`/`Long.compare`/`comparingInt` instead?
6. Is `reversed()` placed in the right spot when combined with `thenComparing`?
7. Are there null elements or null keys? Is `nullsFirst/nullsLast` applied at the right layer?
8. When multiple elements compare equal, is stability sufficient or do you need an ID tie-breaker?
9. Does any data change during sorting, or does any getter have side effects or I/O cost?
10. Have you distinguished `List.sort` from `Stream.sorted` and `Collections.sort` according to mutation needs?
11. Have you tested edge data and compared actual output against expected results?

**Conclusion:** `List.sort` and `Comparator` remain the current, concise, and stable way to sort Lists. Factory methods like `comparing`, `comparingInt`, `thenComparing`, `reversed`, and `nullsFirst/nullsLast` express multi-criteria rules accurately, provided comparator correctness and List modifiability are ensured.

## Official Documentation

- [Oracle Java SE 27 — List.sort](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [Oracle Java SE 27 — Comparator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 27 — Collections.sort](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html)
- [Oracle Java SE 27 — Stream.sorted](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
