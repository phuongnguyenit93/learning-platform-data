# Comparator and Composing Sort Criteria

An employee list may need to be sorted by **department ascending**, then **tenure descending**, then **name ascending**, and finally by **employee ID ascending** so two people matching on earlier criteria still have a deterministic order. Writing one giant `if/else` block for all rules makes adding, removing, or changing priorities hard to verify. Java offers an approach aligned with functional programming: treat a comparison rule as **a function value** and compose it from small criteria.

~~~java
import java.util.Comparator;

record Employee(String id, String department, String name, int years) {}

Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        )
        .thenComparing(Employee::name)
        .thenComparing(Employee::id);
~~~

We do not have to manually write "if department ties then compare tenure, then name, then ID": `thenComparing` expresses **lexicographic ordering**. Lambdas and method references such as `Employee::department` act as key extractors; `Comparator.comparing` turns them into composable criteria.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. Through a familiar API, we practice thinking about **higher-order functions, composition, algebraic laws, pure functions, immutable data, side effects, and optimization trade-offs**. This also lays groundwork for evaluating `map`, `filter`, `fold`/`reduce`, Functor, or Monad: functional expressions may look concise, yet their semantics still depend on the laws of each operation.

After this lesson, you will be able to:

- Read and write `Comparator<T>`, `compare`, `comparing`, `comparingInt`, `comparingLong`, `comparingDouble`, `thenComparing`, and `reversed` accurately.
- Design **multi-criteria**, **mixed-direction** orderings with `null` handling and clear *tie-breaker* keys.
- Explain the `Comparator` contract: sign of results, sign antisymmetry, transitivity, congruence when comparing equal to 0, and consistency with `equals`.
- Distinguish stable list sorting from key equivalence in `TreeSet`/`TreeMap`.
- Avoid comparators with side effects, clock dependencies, mutable reads, or overly expensive key computation.
- Write behavioral and property-based tests rather than relying on sort-algorithm implementation details.

## 1. What Is `Comparator` in the Functional Model?

In Java, `Comparator<T>` is a **functional interface** representing an ordering relation between two values of type `T`.

~~~java
@FunctionalInterface
public interface Comparator<T> {
    int compare(T left, T right);
    // Besides compare, the interface includes additional helper methods.
}
~~~

This is an abbreviated signature for learning; the real `Comparator` also has methods like `equals`, `reversed`, and static/default factory methods.

Type-wise:

\[
\operatorname{compare}:T\times T\longrightarrow \mathbb{Z}.
\]

However, **the exact magnitude of the returned integer matters less than its sign**:

| `compare(a, b)` | Meaning |
| --- | --- |
| **Negative** | `a` comes **before** `b` |
| **0** | `a` and `b` are **equivalent in order under this comparator** |
| **Positive** | `a` comes **after** `b` |

~~~java
import java.util.Comparator;

Comparator<Integer> ascending = Integer::compare;

System.out.println(ascending.compare(2, 5) < 0); // true
System.out.println(ascending.compare(5, 2) > 0); // true
System.out.println(ascending.compare(5, 5) == 0); // true
~~~

**Do not** assume `compare(a,b)` always returns exactly `-1`, `0`, or `1`: Java only requires the **sign** to match. Check `compare(a,b) < 0` instead of `compare(a,b) == -1`.

### 1.1. Why Is This a Functional Interface?

We can pass a lambda to any API requiring `Comparator<T>`:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("Lan", "An", "Minh"));
names.sort((left, right) -> left.compareTo(right));

System.out.println(names); // [An, Lan, Minh]
~~~

`List.sort` accepts a comparator as a **function argument**. It decides the sorting algorithm; the comparator decides **what "before/after" means**. This is a classic **higher-order function**: a general algorithm receives caller-supplied behavior.

`Comparator` does not need to know whether data comes from a REST API, database, or Stream pipeline. It simply receives two values under its defined contract.

## 2. Writing Comparators Directly and the Subtraction-Overflow Pitfall

A simple integer comparison:

~~~java
Comparator<Integer> good = (a, b) -> Integer.compare(a, b);
~~~

Yet many developers write:

~~~java
Comparator<Integer> dangerous = (a, b) -> a - b;
~~~

The expression `a - b` **can overflow**. In Java, `int` subtraction wraps around on overflow, producing the wrong sign:

~~~java
int a = 2_000_000_000;
int b = -2_000_000_000;

System.out.println(a > b);                  // true
System.out.println(a - b);                  //  -294967296 (int overflow)
System.out.println(Integer.compare(a, b));  // 1
~~~

In ascending order, `a` must come **after** `b`, yet subtraction returns a negative number, causing the comparator to report the reverse.

**Rule:** use `Integer.compare`, `Long.compare`, `Double.compare`, or `Comparator.comparingInt/comparingLong/comparingDouble`; never subtract arbitrary values and rely on the sign for comparison.

~~~java
Comparator<Long> byLong = Long::compare;
Comparator<Double> byDouble = Double::compare;
~~~

For `BigInteger` or `BigDecimal`, use their `compareTo` methods rather than converting to `int` or `double`.

## 3. `Comparator.comparing`: Separating Key Extraction from Comparison

Instead of comparing two objects manually inside a callback, we often need to **extract a key**:

~~~java
record Product(String sku, String name, long priceCents) {}
~~~

Sort by name ascending:

~~~java
Comparator<Product> byName =
    Comparator.comparing(Product::name);
~~~

Read in three steps:

1. `Product::name` is a **key extractor** with shape close to `Function<Product,String>`.
2. `Comparator.comparing` accepts that function and builds a **`Comparator` over `Product`**.
3. When comparing two `Product`s, the comparator extracts both names and compares them by **`String`'s natural ordering**.

~~~java
Product a = new Product("A", "Pen", 15_000);
Product b = new Product("B", "Book", 40_000);

System.out.println(byName.compare(a, b) < 0); // false ("Book" < "Pen")
~~~

Conceptual signature of the common overload:

~~~java
static <T, U extends Comparable<? super U>>
Comparator<T> comparing(Function<? super T, ? extends U> keyExtractor)
~~~

`U` is the key type and must have a **natural ordering** via `Comparable`. This is an important type constraint: not every object has a natural order.

### 3.1. Supplying a Custom Comparator for the Key

If the key should not use its default natural ordering, an overload accepts a key comparator:

~~~java
Comparator<Product> byNameIgnoreCase =
    Comparator.comparing(
        Product::name,
        String.CASE_INSENSITIVE_ORDER
    );
~~~

This illustrates composing **two behaviors**:

~~~text
Product --name()--> String --CASE_INSENSITIVE_ORDER--> ordering
~~~

`CASE_INSENSITIVE_ORDER` does not automatically handle language-specific sorting, diacritics, or proper-noun rules for every locale. When natural language sorting is needed, pick an appropriate collation policy; a later section clarifies this.

### 3.2. Comparing Primitive Keys to Avoid Unnecessary Boxing

Java has specialized key extractors:

~~~java
Comparator<Product> byPrice =
    Comparator.comparingLong(Product::priceCents);

Comparator<Product> byNameLength =
    Comparator.comparingInt(p -> p.name().length());
~~~

`comparingInt` takes `ToIntFunction<T>`, `comparingLong` takes `ToLongFunction<T>`, and `comparingDouble` takes `ToDoubleFunction<T>`. They avoid **boxing** primitive keys into `Integer`, `Long`, or `Double` on every comparison.

Semantically, it is still a **key-extracting comparator**. The difference is leveraging primitive-specialized interfaces.

## 4. `thenComparing`: Lexicographic Composition

Suppose employees must be sorted by department, then name:

~~~java
record Employee(String id, String department, String name, int years) {}

Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(Employee::name);
~~~

Rule:

~~~text
Compare department(a) with department(b):
    if non-zero -> return that result immediately
    if 0        -> compare name(a) with name(b)
~~~

Conceptual signature:

~~~java
Comparator<T> thenComparing(Comparator<? super T> other)
~~~

`thenComparing` **does not replace** the first comparator. It creates a new comparator that uses `other` as a **tie-breaker when the prior criterion returns 0**.

### 4.1. Pure-Function Model

~~~java
Comparator<Employee> byDepartment =
    Comparator.comparing(Employee::department);

Comparator<Employee> byName =
    Comparator.comparing(Employee::name);

Comparator<Employee> combined =
    byDepartment.thenComparing(byName);
~~~

Conceptually:

\[
(c_1\diamond c_2)(a,b)=
\begin{cases}
c_1(a,b), & c_1(a,b)\ne0,\\
c_2(a,b), & c_1(a,b)=0.
\end{cases}
\]

The symbol \(\diamond\) denotes **priority-based comparator chaining**. It is not arithmetic addition: we do not add the two `compare` results.

A comparator implementing tie-breaking manually:

~~~java
Comparator<Employee> explicit =
    (left, right) -> {
        int first = left.department().compareTo(right.department());
        if (first != 0) {
            return first;
        }
        return left.name().compareTo(right.name());
    };
~~~

`thenComparing` expresses the exact same structure without repeating boilerplate.

### 4.2. Criterion Order Matters

~~~java
Comparator<Employee> departmentThenName =
    Comparator.comparing(Employee::department)
        .thenComparing(Employee::name);

Comparator<Employee> nameThenDepartment =
    Comparator.comparing(Employee::name)
        .thenComparing(Employee::department);
~~~

These two comparators **are not equivalent in general**. In the first, department has highest priority; in the second, name has highest priority.

**Comparator composition is prioritized**, not an arbitrary join whose order can be permuted.

## 5. Sorting Multiple Criteria in Different Directions

A common requirement:

1. `department` **A → Z**.
2. `years` **descending**.
3. `name` **A → Z**.
4. `id` **A → Z** as tie-breaker.

~~~java
Comparator<Employee> byDepartment =
    Comparator.comparing(Employee::department);

Comparator<Employee> byYearsDescending =
    Comparator.comparingInt(Employee::years).reversed();

Comparator<Employee> order =
    byDepartment
        .thenComparing(byYearsDescending)
        .thenComparing(Employee::name)
        .thenComparing(Employee::id);
~~~

This is very readable: **each criterion defines its own direction locally**, then criteria are chained in priority order.

### 5.1. Pitfall: `.reversed()` Reverses the Entire Preceding Comparator

~~~java
Comparator<Employee> wrongForRequirement =
    Comparator.comparing(Employee::department)
        .thenComparingInt(Employee::years)
        .reversed();
~~~

Calling `reversed()` at **the end of the chain** reverses **the entire composed comparator**: both `department` and `years` are inverted. That is **not** "department ascending, tenure descending."

Reverse **only the comparator for the descending field**:

~~~java
Comparator<Employee> intended =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        );
~~~

Or supply a key comparator on that specific criterion:

~~~java
Comparator<Employee> departmentsDescending =
    Comparator.comparing(
        Employee::department,
        Comparator.reverseOrder()
    );
~~~

`Comparator.reverseOrder()` reverses **the key's natural order** and suits `Comparable` key types. Do not confuse it with calling `.reversed()` on a multi-criterion composed comparator.

### 5.2. Do Not Blindly Write `-value` or `-compare(...)`

~~~java
// Avoid:
// Comparator<Employee> byYearsDesc = Comparator.comparingInt(e -> -e.years());
~~~

If a key can be `Integer.MIN_VALUE`, negating `-value` overflows and yields the wrong order. Likewise, `-other.compare(a,b)` can overflow if `compare` returns `Integer.MIN_VALUE`.

**Use `.reversed()`** or swap argument order via appropriate APIs; library methods express intent without depending on the magnitude of a `compare` result.

## 6. Tie-Breaking and Ordering Determinism

If sorting only by department and tenure, two employees in the same department with the same tenure are considered **equal in order** by the comparator:

~~~java
Comparator<Employee> coarseOrder =
    Comparator.comparing(Employee::department)
        .thenComparingInt(Employee::years);
~~~

`coarseOrder.compare(a,b) == 0` **does not prove `a.equals(b)`**. It only means the comparator does not distinguish the two objects using **the chosen keys**.

When a UI needs consistent ordering across repeated fetches, add a meaningful, stable tie-breaker key:

~~~java
Comparator<Employee> completeOrder =
    Comparator.comparing(Employee::department)
        .thenComparingInt(Employee::years)
        .thenComparing(Employee::name)
        .thenComparing(Employee::id);
~~~

**Note:** Adding `id` makes the order strictly total **only if IDs are truly unique and key fields do not unexpectedly change**. Non-unique or `null` IDs can still produce pairs comparing to 0.

### 6.1. Why Does Result Stability Matter?

An API query may return rows in an unspecified order. If a comparator has many tied groups, **elements inside each group may appear in input order**, which can vary between fetches.

A **stable** sort preserves the relative order of elements where `compare == 0`. It **does not create a deterministic order independent of input**. A unique-ID tie-breaker is a better tool when order must be determined strictly by data content.

This is especially important for pagination, report exports, UI synchronization, and snapshot comparisons.

## 7. `null`: Distinguishing Null Objects from Null Keys

Java permits `null` references; many default comparators **do not tolerate** them.

~~~java
Comparator<Employee> byName =
    Comparator.comparing(Employee::name);

// byName.compare(null, someEmployee) usually throws NullPointerException.
// If someEmployee.name() == null, comparing Strings can also fail.
~~~

Two kinds of `null` require separate policies:

1. **The `Employee` element itself is `null`.**
2. **The element is non-null, yet its `name` key field is `null`.**

### 7.1. Allowing `null` Elements

~~~java
Comparator<Employee> normal =
    Comparator.comparing(Employee::name);

Comparator<Employee> nullEmployeesLast =
    Comparator.nullsLast(normal);
~~~

`Comparator.nullsLast` places **`null` elements after non-null elements**. Given two `null` elements, it returns 0 without invoking `normal`.

**Pitfall when chaining after a null wrapper:**

~~~java
// Avoid if the list may contain two nulls:
Comparator<Employee> unsafe =
    Comparator.nullsLast(Comparator.comparing(Employee::name))
        .thenComparing(Employee::id);
~~~

Two `null` elements tie in the first comparator; `thenComparing(Employee::id)` may then run on `null`, causing `NullPointerException`.

**Compose all criteria first, then wrap element-level null handling on the outside:**

~~~java
Comparator<Employee> safe =
    Comparator.nullsLast(
        Comparator.comparing(Employee::name)
            .thenComparing(Employee::id)
    );
~~~

Then **two `null` elements** are handled at the outer layer and never enter the inner comparator.

### 7.2. Allowing `null` Key Fields

Suppose `name` may be absent, while the object itself is always non-null:

~~~java
Comparator<Employee> byNullableName =
    Comparator.comparing(
        Employee::name,
        Comparator.nullsLast(Comparator.naturalOrder())
    );
~~~

Here `Comparator.nullsLast(...)` handles the **`String` key** returned by `Employee::name`. It **does not** allow `Employee` elements themselves to be `null`.

### 7.3. Descending Key While Keeping `null` Last

~~~java
record Candidate(String id, Integer score) {}

Comparator<Candidate> descendingScoreNullLast =
    Comparator.comparing(
        Candidate::score,
        Comparator.nullsLast(Comparator.reverseOrder())
    ).thenComparing(Candidate::id);
~~~

Here:

- **Non-null** scores are sorted descending.
- `null` stays **last**, regardless of score direction.
- `id` breaks ties if two scores match or both are `null`.

Writing `Comparator.comparing(..., Comparator.nullsFirst(...)).reversed()` would **flip `null` position too**; do that only if it is the actual requirement.

### 7.4. Not All Data Should Allow Null

In Functional Programming design, you can **validate inputs upfront** and represent missing values with `Optional` or explicit domain types rather than letting every comparator handle `null`. `nullsFirst/nullsLast` are useful at data boundaries, yet do not replace defining a contract for **missing data states**.

## 8. Strings, Case Sensitivity, and Locale Ordering

With `Comparator.comparing(Employee::name)`, Java uses `String.compareTo` when `name` is a `String`. This is **lexicographic order over UTF-16 code units**, **not** automatically natural language ordering for Vietnamese.

~~~java
Comparator<String> natural = Comparator.naturalOrder();
Comparator<String> insensitive = String.CASE_INSENSITIVE_ORDER;
~~~

`String.CASE_INSENSITIVE_ORDER` fits some technical purposes, yet should not be called full **multilingual collation**.

### 8.1. Use `Collator` When Business Needs Locale-Aware Collation

~~~java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator collator = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);

Comparator<String> vietnameseNames =
    (left, right) -> collator.compare(left, right);
~~~

`Collator` compares according to locale rules and collation settings, useful for display names. Keep in mind:

- Collation can depend on **locale, CLDR/language data version, and strength settings**.
- Two distinct strings may compare equal at a given collation strength; if a strictly distinguishing order is needed, add an appropriate tie-breaker key.
- `Collator` is a configurable mutable object; do not mutate it while sorting, and do not assume a single instance is safe to share across threads without checking its thread-safety policy.
- If results must be reproducible across systems, control collation versions/specifications.

Example using the name comparator for employees:

~~~java
Comparator<Employee> byVietnameseName =
    Comparator.comparing(
        Employee::name,
        (left, right) -> collator.compare(left, right)
    ).thenComparing(Employee::id);
~~~

**Do not call `toLowerCase()` without a locale and assume all Unicode sorting issues are solved.** Case conversion and natural language collation are two distinct requirements.

### 8.2. Case-Insensitive Order and `TreeSet`

~~~java
import java.util.Set;
import java.util.TreeSet;

Set<String> codes = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
System.out.println(codes.add("Ab")); // true
System.out.println(codes.add("aB")); // false
System.out.println(codes.size());    // 1
~~~

The comparator treats `"Ab"` and `"aB"` as equal in order. **`TreeSet` relies on `compare == 0` to decide duplicate elements**, even though `"Ab".equals("aB")` is `false`. This is an important example of a `Comparator` being **not necessarily consistent with `equals`**.

## 9. The `Comparator` Contract: Not Just Any `int`-Returning Callback

Java requires a `Comparator` to satisfy properties so sorting and ordered collections work consistently.

Let \(c(x,y)\) be `compare(x,y)`, and \(\operatorname{sgn}\) be the sign function (negative / 0 / positive). Core conditions:

### 9.1. Sign Antisymmetry

\[
\operatorname{sgn}(c(x,y))=-\operatorname{sgn}(c(y,x)).
\]

If `x` comes before `y`, then `y` must come after `x`. The **integer magnitudes** returned need not be exact opposites; only their **signs** must correspond.

### 9.2. Transitivity

If \(c(x,y)>0\) and \(c(y,z)>0\), then \(c(x,z)>0\). Likewise for the negative direction via antisymmetry and transitivity.

A comparator saying `a < b`, `b < c`, yet `c < a` does not define a valid ordering for sort algorithms to rely on.

### 9.3. Congruence When Returning 0

If \(c(x,y)=0\), then for all `z` in the valid domain:

\[
\operatorname{sgn}(c(x,z))=\operatorname{sgn}(c(y,z)).
\]

In other words, two elements deemed equal in order by the comparator must have **the same ordering relationship** with all other elements. This ensures equivalence classes under the comparator are consistently ordered.

### 9.4. Consistency with `equals`: Recommended When Needed for `Set`/`Map`

**Consistent with equals** means:

\[
c(x,y)=0 \Longleftrightarrow x.equals(y).
\]

This is **strongly recommended** when a comparator is used in sorted sets/maps, though **not every `Comparator` is forced to satisfy it**. For example, a comparator using only names can define a valid ordering even when two employees with different IDs share a name; however, it can cause surprising behavior in a `TreeSet`.

**Core point:** the sorting contract requires **ordering** properties, whereas `equals`'s concept of **domain identity** may differ. When they differ, understand and document the consequences.

## 10. Law-Breaking Comparators Can Make Sorting Fail

A cyclic example on values 0, 1, 2:

~~~java
Comparator<Integer> cyclic = (a, b) -> {
    if (a.equals(b)) return 0;
    return ((a + 1) % 3 == b) ? -1 : 1;
};
~~~

Under this comparator:

~~~text
0 < 1
1 < 2
2 < 0
~~~

It is **not transitive**, because `0 < 1`, `1 < 2`, yet `0 > 2`. This is **not a valid `Comparator`** under Java's contract.

With a contract-violating comparator, some JDK sort algorithms **may throw** `IllegalArgumentException` reporting that the comparison method violates its general contract. However, **do not rely on the exception always appearing**: small inputs may finish sorting without detecting inconsistency, or return meaningless, unstable results.

Thus, **never just test "called `sort` without throwing"** to conclude a comparator is right. Verify the ordering properties with tests and boundary data.

## 11. Sorting a List: Side Effect or New Value?

Java offers multiple APIs:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(3, 1, 2));
source.sort(Comparator.naturalOrder());

System.out.println(source); // [1, 2, 3]
~~~

`List.sort` **mutates element order on the list itself**. This is a data-mutating effect observable by anyone holding a reference to that list.

To keep the input unchanged:

~~~java
List<Integer> input = List.of(3, 1, 2);

List<Integer> sortedCopy = input.stream()
    .sorted(Comparator.naturalOrder())
    .toList();

System.out.println(input);      // [3, 1, 2]
System.out.println(sortedCopy); // [1, 2, 3]
~~~

`Stream.sorted` is a **stateful intermediate operation**; it describes sorting and normally executes when the pipeline has a terminal operation like `toList`. `Stream.toList()` (Java 16+) returns a list that disallows modification via mutating list methods; **this does not automatically make element objects inside immutable**.

### 11.1. Is Sorting Stable?

In Java, `List.sort` is specified to be **stable**: if the comparator returns 0 for two elements, their relative order in the list is not swapped.

`Stream.sorted` also guarantees stability **for streams with an encounter order (ordered streams)**. For **unordered** streams, stability is not guaranteed.

~~~java
record Task(String id, int priority) {}

List<Task> tasks = List.of(
    new Task("A", 1),
    new Task("B", 2),
    new Task("C", 1)
);

List<Task> sorted = tasks.stream()
    .sorted(Comparator.comparingInt(Task::priority))
    .toList();

// In this ordered stream, A stays before C.
~~~

Stability **only preserves input order within tied groups**; it does not substitute for a tie-breaker key when input comes from a source with non-deterministic order.

### 11.2. `Collections.sort` and Copying

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<Integer> input = List.of(4, 1, 3);
List<Integer> copy = new ArrayList<>(input);
Collections.sort(copy);

System.out.println(input); // [4, 1, 3]
System.out.println(copy);  // [1, 3, 4]
~~~

`Collections.sort` mutates the supplied list; **copying beforehand** isolates the original input. Choose `List.sort`, `Collections.sort`, or Stream based on API contract, desired immutability, and performance needs, not merely syntax brevity.

## 12. `TreeSet`/`TreeMap`: `compare == 0` Affects Stored Data

With `TreeSet` and `TreeMap`, a comparator **does not merely control display order**. It is central to key identity in ordered structures.

~~~java
import java.util.Comparator;
import java.util.TreeSet;

record Person(String id, String name) {}

Comparator<Person> byName = Comparator.comparing(Person::name);

TreeSet<Person> people = new TreeSet<>(byName);
System.out.println(people.add(new Person("P01", "Lan"))); // true
System.out.println(people.add(new Person("P02", "Lan"))); // false
System.out.println(people.size());                        // 1
~~~

Both records have different IDs, and `record` defines `equals` using both ID and name. Yet the comparator compares only names and returns **0**, so `TreeSet` treats them as **equivalent order keys** and does not keep both.

### 12.1. When Using `TreeMap`

~~~java
import java.util.Comparator;
import java.util.TreeMap;

TreeMap<String, Integer> map =
    new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

map.put("id", 1);
map.put("ID", 2);

System.out.println(map.size());    // 1
System.out.println(map.get("Id")); // 2
~~~

The comparator treats all three spellings as equal in order, so they behave as **the same key** in `TreeMap`. This may be the intended feature for case-insensitive codes, yet it must be designed deliberately.

### 12.2. Choosing Comparators for Sorted Collections

- To **avoid losing records with distinct IDs**, include the ID in the comparator where appropriate.
- To support **case-insensitive keys**, pick an appropriate comparator and understand that distinct strings are treated as one key.
- If the domain defines `equals` by ID while sorting by name, consider **two separate structures**: `Map<ID,Person>` for identity and a sorted `List<Person>` for display.
- Never mutate a sort-key field of an object **after** inserting it into a `TreeSet` or as a `TreeMap` key without updating the structure. Internal tree ordering may no longer match the comparator.

**No single comparator fits every purpose.** UI sorting and key identity in sorted sets/maps have different contracts.

## 13. Comparing Floating-Point Numbers: `NaN` and `-0.0`

With `double`, comparison is not simply `<` or `>`:

~~~java
import java.util.Comparator;

Comparator<Double> numeric = Double::compare;

System.out.println(Double.compare(Double.NaN, Double.POSITIVE_INFINITY) > 0);
// true

System.out.println(Double.compare(-0.0, +0.0) < 0);
// true
~~~

`Double.compare` establishes a total order usable for sorting:

- `-0.0` is distinguished from `+0.0`, with `-0.0` coming first.
- `NaN` is treated as greater than all other double values, including `+Infinity`, per the method's rules.
- `NaN` values are treated as equal by `Double.compare` for comparison purposes.

~~~java
record Measure(String id, double value) {}

Comparator<Measure> byValue =
    Comparator.comparingDouble(Measure::value);
~~~

In measurement reports, `NaN` usually indicates **invalid or missing measurement data**, not a value that should silently sort last like the largest number. If the business contract forbids `NaN`/Infinity, **validate data before sorting**.

### 13.1. Do Not Hand-Roll Comparators with `==` and `<`

~~~java
// Breaks contract on NaN:
Comparator<Double> wrong = (a, b) -> {
    if (a < b) return -1;
    if (a > b) return 1;
    return 0;
};
~~~

For `NaN`, both `<` and `>` are false; the comparator above returns 0 between `NaN` and every other number, even though those numbers differ from one another. This breaks **transitivity of equivalence (congruence for 0)**.

Use `Double.compare`/`comparingDouble` or an explicit domain policy, and test boundary values.

## 14. Comparators Must Be Stable and Side-Effect-Free

A comparator can be invoked **many times, in an order inconvenient to predict**, depending on algorithm and dataset. It **is not a callback with a fixed invocation count**.

Dangerous example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Comparator;

AtomicInteger counter = new AtomicInteger();

Comparator<String> unstable = (a, b) -> {
    int call = counter.incrementAndGet();
    return (call % 2 == 0) ? a.compareTo(b) : b.compareTo(a);
};
~~~

The same pair `a`, `b` can sort ascending one time and descending the next. The comparator violates ordering properties, making output unpredictable and potentially causing sort algorithms to throw.

### 14.1. Do Not Read the Clock, Randomness, or Mutable State Inside `compare`

~~~java
// Avoid:
// Comparator<Task> byDeadline = (a, b) ->
//     Long.compare(a.timeLeft(System.currentTimeMillis()),
//                  b.timeLeft(System.currentTimeMillis()));
~~~

Not only is the comparator expensive; the clock advances during sorting, risking inconsistent comparisons for the same pair.

**Solution:** read a **time snapshot** once at the boundary, then compare keys derived from that snapshot.

~~~java
record Task(String id, long deadlineEpochMillis) {}

long nowMillis = System.currentTimeMillis(); // read once at the boundary

Comparator<Task> byTimeRemaining =
    Comparator.comparingLong(
        task -> task.deadlineEpochMillis() - nowMillis
    );
~~~

This illustrates fixing time. If extreme timestamps could overflow when subtracting, **compare deadlines directly** or use appropriate arithmetic; subtracting a fixed `nowMillis` without overflow produces the same order as comparing deadlines.

~~~java
Comparator<Task> saferByDeadline =
    Comparator.comparingLong(Task::deadlineEpochMillis);
~~~

Here is an interesting insight: **the best design optimization can be eliminating the subtraction altogether** because it is unnecessary to determine order.

### 14.2. Do Not Query Databases Inside a Comparator

~~~text
sort(items, (a,b) -> compare(repository.loadScore(a),
                             repository.loadScore(b)))
~~~

A comparator performing I/O couples sorting to network behavior, call order, transient errors, and data changing between reads. Read volume can also be high because sorting performs many comparisons.

Alternative:

1. Load a **snapshot of required keys** before sorting.
2. Validate keys / resolve missing-data policies.
3. Run a **pure comparator over the loaded data**.
4. Perform output I/O only at the application boundary.

This follows **functional core, imperative shell**: ordering logic suffers no hidden side effects.

## 15. `Comparator` and Immutable Data

Suppose a `TreeSet` contains objects with a mutable `priority` field:

~~~java
final class MutableTask {
    final String id;
    int priority;

    MutableTask(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}
~~~

If the comparator uses `priority` and code mutates `priority` of an object **already inside the `TreeSet`**, the tree may no longer reflect the new order. `contains`, `remove`, or iteration can behave unexpectedly.

~~~java
import java.util.Comparator;
import java.util.TreeSet;

Comparator<MutableTask> order =
    Comparator.comparingInt(task -> task.priority);

TreeSet<MutableTask> set = new TreeSet<>(order);
MutableTask a = new MutableTask("A", 10);
MutableTask b = new MutableTask("B", 20);
set.add(a);
set.add(b);

// Do not mutate sort keys while elements remain in the set.
a.priority = 30;
~~~

One approach is using **`record` or immutable classes** and **creating a new value** when state changes:

~~~java
record TaskSnapshot(String id, int priority) {}

TaskSnapshot before = new TaskSnapshot("A", 10);
TaskSnapshot after = new TaskSnapshot(before.id(), 30);
~~~

When a key must change in a sorted set, remove the old element and insert the new element per policy. Immutable data ensures the comparator observes stable keys throughout sorting; still, if the comparator reads mutable external state, **element immutability alone is not enough**.

## 16. Key Extraction Cost and Controlled Optimization

Sorting typically requires \(O(n\log n)\) comparisons in standard general-purpose algorithms. With `Comparator.comparing`, **the key extractor may be invoked multiple times** for the same element.

~~~java
Comparator<Document> byScore =
    Comparator.comparingInt(Document::calculateExpensiveScore);
~~~

Here `Document` is a hypothetical type with `calculateExpensiveScore`. If computing the score is expensive, repeated calls can dominate runtime.

**Solution:** compute keys **once** in a preparation step, then sort by keys stored in an immutable object.

~~~java
import java.util.Comparator;
import java.util.List;

record Document(String id, String content) {}
record Ranked(Document document, int score) {}

static int score(Document d) {
    return d.content().length();
}

static List<Document> sortedByScore(List<Document> input) {
    return input.stream()
        .map(doc -> new Ranked(doc, score(doc)))
        .sorted(
            Comparator.comparingInt(Ranked::score)
                .thenComparing(r -> r.document().id())
        )
        .map(Ranked::document)
        .toList();
}
~~~

This pattern is known as **decorate–sort–undecorate**:

~~~text
Document -> (Document, Key) -> sort by Key -> Document
             computed once      reads Key only
~~~

**Trade-off:** extra memory is needed for keys and wrapper objects; for very cheap keys, this can be slower due to allocations. Measure on real data rather than optimizing by guesswork.

### 16.1. Remembering Primitive Key Comparison Directions

When comparing multiple `long`, `int`, or `double` fields, use `thenComparingLong`, `thenComparingInt`, and `thenComparingDouble` for ascending fields; for a descending field, pass a `.reversed()` sub-comparator:

~~~java
Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        );
~~~

This is generally easier to read and less prone to sign errors than manually negating numbers.

## 17. Do Not Confuse Sorting, Filtering, Grouping, and Aggregation

`Comparator` answers **"which of two elements comes first?"**, not **"which elements are kept?"** or **"which group do elements belong to?"**

~~~java
import java.util.List;
import java.util.Comparator;

record Order(String id, String department, int quantity) {}

List<Order> orders = List.of(
    new Order("O1", "A", 3),
    new Order("O2", "B", 1),
    new Order("O3", "A", 2)
);

List<Order> filteredAndSorted = orders.stream()
    .filter(order -> order.quantity() >= 2)
    .sorted(
        Comparator.comparing(Order::department)
            .thenComparing(Order::id)
    )
    .toList();
~~~

In the pipeline:

- `filter` takes `Predicate<Order>` to **select elements**.
- `sorted` takes `Comparator<Order>` to **determine ordering**.
- `map` takes a `Function<A,B>` to transform data.
- `collect`/`reduce` **aggregates** using an appropriate operation.

These operations compose thanks to clear types. Yet **one step cannot arbitrarily substitute for another**: `sorted` changes observed order; `filter` changes the element set; `reduce` may require associativity under optimization or parallel execution.

### 17.1. Sort Then Take Top K

~~~java
List<Order> topTwo = orders.stream()
    .sorted(
        Comparator.comparingInt(Order::quantity).reversed()
            .thenComparing(Order::id)
    )
    .limit(2)
    .toList();
~~~

Here we sort descending by `quantity`, then pick the first two elements. An ID tie-breaker makes **top-K output deterministic from data** when quantities tie.

For massive datasets and very small K, sorting the entire dataset may be suboptimal; a heap or top-K selection algorithm can be used instead, while still defining a consistent comparator and tie-breaking policy.

## 18. Complete Case Study: Explainable Employee Ordering

Requirements for an internal HR report:

1. Department **ascending**.
2. Within the same department, more years of service comes **first**.
3. With equal years, name **ascending**.
4. If still tied, **ID ascending**.

Standalone Java 17 example:

~~~java
import java.util.Comparator;
import java.util.List;

public final class EmployeeSortingDemo {
    record Employee(
        String id,
        String department,
        String name,
        int years
    ) {}

    private static final Comparator<Employee> BY_DEPARTMENT =
        Comparator.comparing(Employee::department);

    private static final Comparator<Employee> BY_YEARS_DESC =
        Comparator.comparingInt(Employee::years).reversed();

    private static final Comparator<Employee> DISPLAY_ORDER =
        BY_DEPARTMENT
            .thenComparing(BY_YEARS_DESC)
            .thenComparing(Employee::name)
            .thenComparing(Employee::id);

    public static void main(String[] args) {
        List<Employee> employees = List.of(
            new Employee("E01", "Tech", "An", 5),
            new Employee("E02", "Sales", "Binh", 4),
            new Employee("E03", "Tech", "Linh", 3),
            new Employee("E04", "Tech", "Mai", 5),
            new Employee("E05", "Sales", "Hoa", 4)
        );

        List<Employee> sorted = employees.stream()
            .sorted(DISPLAY_ORDER)
            .toList();

        sorted.forEach(employee ->
            System.out.println(employee.id())
        );

        System.out.println("Original first: " + employees.get(0).id());
    }
}
~~~

Output:

~~~text
E02
E05
E01
E04
E03
Original first: E01
~~~

Explanation:

- `Sales` comes before `Tech` in natural order of the ASCII strings in this example.
- Both Sales employees have `years=4`, so `Binh` comes before `Hoa`.
- Within Tech, 5-year employees precede the 3-year employee.
- `An` comes before `Mai` within the 5-year Tech group.
- `id` does not change order on this sample dataset, yet serves as the **final tie-breaker** when earlier keys match.
- The original `employees` list still starts with `E01`, because the example uses `stream().sorted().toList()` rather than mutating the input list.

### 18.1. Designing a Comparator as a Small Business Specification

A multi-level comparator can be viewed as an **ordering specification**:

~~~text
OrderSpec:
  department ASC
  years DESC
  name ASC
  id ASC
~~~

The specification can be assembled from small comparators with business-descriptive names. If requirements change to department descending while tenure remains descending, swap only the department comparator instead of accidentally placing `.reversed()` at the end of the whole chain.

If sort order is chosen via client configuration, **restrict allowed fields and directions to an explicit allowlist**. Never let arbitrary network input specify reflection methods or code to run inside a comparator.

## 19. Testing Comparators by Example and by Law

A solid test suite should verify not only **one sorted sample list**, but also the comparison contract itself.

### 19.1. Testing Key-Priority Outcomes

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Comparator;

class EmployeeOrderTest {
    record Employee(String id, String department, String name, int years) {}

    static final Comparator<Employee> ORDER =
        Comparator.comparing(Employee::department)
            .thenComparing(
                Comparator.comparingInt(Employee::years).reversed()
            )
            .thenComparing(Employee::name)
            .thenComparing(Employee::id);

    @org.junit.jupiter.api.Test
    void ordersDepartmentBeforeYears() {
        Employee sales = new Employee("S1", "Sales", "Lan", 1);
        Employee tech = new Employee("T1", "Tech", "An", 20);

        assertTrue(ORDER.compare(sales, tech) < 0);
    }

    @org.junit.jupiter.api.Test
    void ordersYearsDescendingWithinDepartment() {
        Employee more = new Employee("A", "Tech", "An", 10);
        Employee less = new Employee("B", "Tech", "An", 2);

        assertTrue(ORDER.compare(more, less) < 0);
    }

    @org.junit.jupiter.api.Test
    void usesIdAsFinalTieBreaker() {
        Employee first = new Employee("E01", "Tech", "An", 3);
        Employee second = new Employee("E02", "Tech", "An", 3);

        assertTrue(ORDER.compare(first, second) < 0);
    }
}
~~~

This illustrates JUnit Jupiter and requires the JUnit dependency to run in a project. Testing **business intent** catches misplaced `.reversed()` calls early.

### 19.2. Checking Laws Over Sample Datasets

For every pair `x`, `y`:

~~~text
sgn(compare(x,y)) == -sgn(compare(y,x))
compare(x,x) == 0
~~~

For every triple `x`, `y`, `z`, check:

~~~text
If compare(x,y) > 0 and compare(y,z) > 0
then compare(x,z) > 0.

If compare(x,y) == 0
then sgn(compare(x,z)) == sgn(compare(y,z)).
~~~

These criteria are ideal for **property-based testing** on values generated from the valid domain. Testing over a finite set of inputs **is not a universal proof**, yet it catches overflow, reversed directions, and stateful comparators.

### 19.3. Testing Boundary Cases

- `Integer.MIN_VALUE` and `Integer.MAX_VALUE` to expose `a-b` overflow bugs.
- Two records **matching on all earlier keys** but differing in ID.
- `null` keys and `null` elements if permitted by the contract.
- `Double.NaN`, `-0.0`, `+0.0`, and `Infinity` when sorting `double`.
- Unicode strings with diacritics, near-identical names, and mixed case.
- Empty list, single element, all keys equal.
- Data with identical content in **different input orders**, if deterministic output independent of input is required.

**Do not assert on the runtime class name of a lambda or JDK-generated `Comparator` structure.** What matters is observed outcomes and ordering laws.

## 20. Trade-offs When Composing Comparators in Real Systems

Chaining criteria with `thenComparing` is convenient, yet does not replace architectural decisions:

| Context | Reasonable choice | Trade-off / limitation |
| --- | --- | --- |
| Small list in UI | `stream().sorted(comparator).toList()` | Readable, allocates memory for output |
| Mutable list needing in-place sort | `list.sort(comparator)` | Mutates input order; callers holding references observe it |
| Data with nullable keys | `comparing(..., nullsFirst/nullsLast)` | Must distinguish null elements from null keys |
| Multilingual reports | Locale-configured `Collator` | Comparison cost; may vary by config/version |
| Very large datasets | Precompute keys or sort in database | Must benchmark and align semantics with data store |
| Paginated queries | Ordering with unique tie-breaker | Still needs cursor/snapshot strategy if data mutates between pages |
| Sorted Set/Map | Comparator matching key identity | `compare == 0` can drop/merge distinct values |
| Parallel sorting | Pure comparator, immutable keys, no shared mutable `Collator` | Still fails consistency if comparator breaks laws |

### 20.1. Database Sorting and Java Sorting Can Differ

An SQL `ORDER BY department ASC, years DESC` **is not by default completely equivalent** to a Java comparator:

- Databases may use a different **collation** for strings.
- `NULLS FIRST/LAST` defaults may differ by DBMS.
- Numeric types and comparisons can have different edge semantics.
- Tied rows may be returned **in non-fixed order** without a tie-breaker key.

If an application paginates via SQL and sorts further in Java, both layers must share a **consistent ordering contract**; do not assume Java's `String.compareTo` matches database collation.

### 20.2. When You Need Grouping, Do Not Fake It with Sorting

If the goal is total revenue by department, `groupingBy` combined with `reducing` or an appropriate aggregator expresses the meaning better than sorting and scanning contiguous runs. Sorting is **determining order**, not **summing**.

An addition inside `reduce` can have floating-point associativity issues; that is a separate assumption, not "fixed" merely by having a lawful `Comparator`.

## 21. Error-Prone Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`compare` must return -1, 0, or 1." | Contract depends on **sign** (negative / 0 / positive); fixed magnitudes are not required. |
| "Comparing integers with `a-b` always works." | Can overflow `int`; use `Integer.compare`/`comparingInt`. |
| "`thenComparing` adds two criteria." | It only runs the next criterion when the previous one returns 0. |
| "`.reversed()` at the end only flips the last field." | It reverses **the entire composed comparator** up to that point. |
| "Reversing direction with `-key` is always safe." | Can overflow on the minimum integer value. |
| "`compare(a,b)==0` means `a.equals(b)`." | A comparator can treat distinct objects as equal in order. |
| "Stable sort creates deterministic order regardless of input." | It preserves input order within ties; use a tie-breaker for source-independent stability. |
| "`nullsLast` on a key also handles null objects." | Null elements and null keys require wrapping at **two different levels**. |
| "Wrapping `nullsLast` first and then `thenComparing` is still safe for two nulls." | Secondary comparator can still be invoked on null; compose criteria first, wrap null on the outside. |
| "`TreeSet` uses `equals` to detect duplicates." | Ordered structures use `compare == 0` to determine key equivalence. |
| "A non-transitive comparator will always throw an exception." | Violations may or may not be detected; there is no full runtime guarantee. |
| "A comparator extracting keys via I/O matches a snapshot." | Data can change between comparisons while introducing effects and latency. |
| "`String.compareTo` gives Vietnamese alphabetical order." | It uses Java's UTF-16 `String` order, not locale collation. |
| "`stream().sorted()` mutates the input list." | It produces a sorted stream for output without mutating the source list in place. |
| "A lawful comparator is automatically a pure function." | The ordering contract requires consistency; a poorly written callback can still contain side effects. |

## 22. Practice Exercises with Solutions

### Exercise 1 — Overflow-Free Integer Comparison

Write an ascending comparator for `Integer` without using `a-b`.

**Solution:**

~~~java
Comparator<Integer> byNumber = Integer::compare;
~~~

Or use `Comparator.naturalOrder()` when types and inference fit. Both express ascending integer order without manual subtraction overflow.

### Exercise 2 — Two-Key Ordering

Given:

~~~java
record Product(String code, long price) {}
~~~

Sort products by **price ascending**, then **code ascending**.

**Solution:**

~~~java
Comparator<Product> order =
    Comparator.comparingLong(Product::price)
        .thenComparing(Product::code);
~~~

Only when prices tie does the comparator fall back to `code`.

### Exercise 3 — Reversing Only the Second Criterion

Given `Employee(id, department, name, years)`. Write the ordering: **department ascending, tenure descending**. Point out the bug in `.thenComparingInt(Employee::years).reversed()`.

**Solution:**

~~~java
Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        );
~~~

Calling `.reversed()` at the end of the whole chain reverses **department too**, violating the requirement.

### Exercise 4 — Two Nulls in a List

Why does the comparator below risk failing when comparing **two null elements**?

~~~java
Comparator<Employee> c =
    Comparator.nullsLast(Comparator.comparing(Employee::name))
        .thenComparing(Employee::id);
~~~

**Solution:** `nullsLast` returns 0 when both elements are null; `thenComparing` then calls `Employee::id` on null values. Compose criteria first, then wrap:

~~~java
Comparator<Employee> safe =
    Comparator.nullsLast(
        Comparator.comparing(Employee::name)
            .thenComparing(Employee::id)
    );
~~~

### Exercise 5 — Null Key and Descending Direction

Given:

~~~java
record Candidate(String id, Integer score) {}
~~~

Write the ordering: **score descending**, `null` scores **last**, then ID ascending.

**Solution:**

~~~java
Comparator<Candidate> order =
    Comparator.comparing(
        Candidate::score,
        Comparator.nullsLast(Comparator.reverseOrder())
    ).thenComparing(Candidate::id);
~~~

Do not reverse the whole comparator with `.reversed()`, as that could move `null` to the front.

### Exercise 6 — `TreeSet` "Dropping" Data

~~~java
TreeSet<Person> people =
    new TreeSet<>(Comparator.comparing(Person::name));

people.add(new Person("P01", "Lan"));
people.add(new Person("P02", "Lan"));
~~~

Assume `Person` is a record with ID and name. How many elements are in the set?

**Solution:** **1**, because the comparator compares only names and deems the two records equivalent (`compare == 0`). To retain both by ID, add `.thenComparing(Person::id)` or use a separate structure keyed by ID.

### Exercise 7 — Stable Sort and Tie-Breakers

Input list `[A(priority=2), B(priority=1), C(priority=2)]` is sorted via `List.sort(Comparator.comparingInt(Task::priority))`. What is the expected order, and is A guaranteed to precede C if input changes to `[C,B,A]`?

**Solution:** for the first input, `[B,A,C]`. If input changes to `[C,B,A]`, stable sort gives `[B,C,A]`. Stability preserves **relative input order**, not A before C. Add `.thenComparing(Task::id)` if ID order is needed.

### Exercise 8 — Cyclic Comparator

A rule states `0<1`, `1<2`, `2<0`. Which law does it violate, and can it be used with `List.sort`?

**Solution:** it violates **transitivity**. It is not a valid ordering relation for `Comparator` in sorting. The algorithm may or may not throw, yet the output cannot represent a valid ordering.

### Exercise 9 — Reading the Clock Inside a Comparator

A comparator calls `System.currentTimeMillis()` on every comparison to compute remaining time for two tasks. Why should you avoid this?

**Solution:** time-dependent values can change across comparator invocations, making ordering unstable. Read **one time snapshot** before sorting or compare fixed deadlines directly. A comparator should be a pure function over stable data.

### Exercise 10 — Tracing Multi-Field Sort Output

Given:

~~~text
E01, Tech, An,   5 years
E02, Sales,Binh, 4 years
E03, Tech, Linh, 3 years
E04, Tech, Mai,  5 years
E05, Sales,Hoa,  4 years
~~~

Sort by department ascending, tenure descending, name ascending, ID ascending. What is the order of IDs?

**Solution:** `E02, E05, E01, E04, E03`. Sales precedes Tech; within Tech, 5 years precedes 3 years; `An` precedes `Mai`.

### Exercise 11 — Using a Mutable Field as a `TreeSet` Key

A `TreeSet` sorts objects by `priority`, yet inserted objects can change `priority`. Can you mutate the field and assume the tree reorganizes automatically?

**Solution:** no. The tree structure does not detect field mutations on objects. Use immutable objects and replace elements via remove/insert policies, or pick a data structure matching your update pattern.

### Exercise 12 — Optimizing Expensive Key Computation

A comparator runs a costly text-analysis function to compute a score on every comparison. Propose an optimization that keeps comparison pure.

**Suggested solution:** compute each record's score **once** in a preparation step, creating an immutable `(document, score)` record; sort by `score`, then extract `document`. The trade-off is extra memory and allocation; measure before and after.

## 23. Checklist When Designing Sort Criteria

Before writing a comparator for an application, ask yourself:

1. **What is the business meaning of the order?** In what priority order are criteria evaluated?
2. **What is each criterion's direction?** Are ASC/DESC placed on the right sub-comparator?
3. **Is there a tie-breaker key?** Must output be deterministic independent of input order?
4. **Are elements or key fields nullable?** Is null handling wrapped at the right level?
5. **What are the key types?** `int`/`long`/`double`/string/decimal/enum; any overflow or special-value risks?
6. **Does the comparator obey ordering laws?** Sign antisymmetry, transitivity, congruence on 0.
7. **Is `compare == 0` compatible with `equals`?** If not, how does it affect `TreeSet`/`TreeMap`?
8. **Is key extraction pure and data stable?** No I/O, changing clock, or mutable state during sorting.
9. **What are the immutability requirements?** `List.sort` mutates input; Streams return separate results.
10. **Do strings need locale collation?** Does `String.compareTo` fit users and language expectations?
11. **Is key extraction expensive?** Consider decorate–sort–undecorate, cached snapshots, or database sorting?
12. **Are there pagination or distributed boundaries?** Are Java/SQL ordering, null policies, and collation consistent?
13. **Have boundary cases been tested?** Min/max int, null, NaN, equal keys, Unicode, reversed input order.

**`Comparator` is a practical example of functional programming thinking in Java: turning ordering relations into passable, composable values.** `comparing` defines the key, `thenComparing` chains criteria by priority, `reversed` sets direction, and `nullsFirst/nullsLast` express absence policies. However, concise lambdas do not substitute for sound laws: comparators must remain consistent, transitive, and stable during use; `compare == 0` has distinct consequences in sorted collections. When criteria are designed clearly on immutable data, with I/O separated from comparisons and contracts properly tested, sorting logic becomes both extensible and reliable.
