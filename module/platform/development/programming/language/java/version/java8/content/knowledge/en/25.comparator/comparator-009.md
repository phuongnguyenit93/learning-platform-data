# Comparator in Java: Testing Equal Keys, Nulls, and Boundary Data

**Parent topic:** Comparator — Java 8 and modern Java versions. **Goal:** write and test `Comparator<T>` so results are correct when multiple objects share the **same sort key**, when objects/keys may be `null`, and when data hits **numeric limits, special floating-point values, or case-varying strings**. This knowledge remains applicable on current JDKs; the standalone examples below are designed to compile with **Java 17+**.

> Core takeaway: `compare(a, b) == 0` means **two objects are equivalent under the comparator's sort criterion**, not necessarily that `a.equals(b)`. This may be harmless for a **stable sort**, yet it is critical for `TreeSet` and `TreeMap`.

## 1. What does Comparator return and what do "equal keys" mean?

Functional signature:

```java
int compare(T first, T second);
```

This is an illustrative API signature of `java.util.Comparator<T>`, not a standalone Java program.

The `compare` method must return:

| Result | Interpretation |
| --- | --- |
| Negative | `first` comes **before** `second` |
| `0` | The two values are **equal under the comparator** |
| Positive | `first` comes **after** `second` |

The return value is **not required** to be strictly `-1`, `0`, `1`. When testing, check the **sign** via `Integer.signum(...)` or `< 0` / `== 0` / `> 0`, rather than comparing against a specific negative/positive number. Using integer subtraction to produce the result can also cause overflow.

Example prioritizing tasks by priority level:

```java
Comparator<Task> byPriority =
        Comparator.comparingInt(Task::priority);
```

This is a snippet inside a class with `record Task(int id, String name, int priority)` and `import java.util.Comparator`. Two tasks `Task(3, "C", 2)` and `Task(2, "B", 2)` share `priority = 2`, so the comparator returns `0`, even though they are two distinct tasks.

**Do not equate:**

- Equality of **sort keys**: `priority(a) == priority(b)`.
- Equality under **Comparator**: `compare(a, b) == 0`.
- Equality under **Object.equals**: `a.equals(b)`; for records, all components participate in comparison.
- Equality by **business identifier key**: e.g., two records sharing `id` — depends on invariants and how the model is designed.

These four concepts can overlap, yet they are not automatically identical.

## 2. Minimum test data matrix

When writing a comparator, do not test only data with distinct keys. A useful test suite covers:

| Test category | Sample data | Expected behavior to verify |
| --- | --- | --- |
| Smaller/larger keys | priority 1 vs. 2 | Correct negative/positive sign |
| **Equal** keys | priority 2 on two tasks with different ids | `compare == 0` if comparing priority only |
| Same object | `compare(a, a)` | Returns `0` |
| Reversed arguments | `compare(a, b)` and `compare(b, a)` | Opposite signs |
| Multiple tied keys | Same priority, name | Subsequent tie-breaker or intended equivalence |
| `null` object | `null` vs. Person | Follows nullsFirst/nullsLast policy, or explicit error |
| Extracted `null` key | `Person.name() == null` | Key comparator must handle null |
| Two `null` keys | Two Persons with different ids, both name null | Explicit tie-breaker or same equivalence group |
| Extreme integers | `Integer.MIN_VALUE`, `Integer.MAX_VALUE` | No comparison overflow |
| Special floating-point values | `NaN`, `±Infinity`, `-0.0`, `+0.0` | Consistent order per `Double.compare` |
| Case-sensitive/insensitive strings | `"java"`, `"JAVA"` | Matches case-sensitive/case-insensitive requirement |
| Equivalent values with different `equals` | `BigDecimal("1.0")` vs `BigDecimal("1.00")` | Impact on `TreeSet`/`TreeMap` |
| Realistic dataset shapes | Empty list, 1 element, many duplicate keys | Not reliant on lucky input order |
| Mutated after insertion | Property used for comparison changes | Avoid breaking sorted collection invariants |

At minimum, include **pairwise tests**, **triple tests** (transitivity), and **collection behavior tests** when the comparator is used in `TreeSet`/`TreeMap`.

## 3. Equal keys: stable sorting and tie-breakers

### 3.1. When a comparator compares only a single key

With `Comparator.comparingInt(Task::priority)`, two tasks with equal priority are considered **equivalent for ordering**. When sorting a source **with an encounter order**, stable sorting APIs such as `List.sort`, `Arrays.sort` for object arrays, and `Stream.sorted` on ordered streams will **not invert the relative order** of elements treated as equal by the comparator.

**Stable sort does not distinguish the tasks**: both tasks still have `compare == 0`. If the output requires a completely deterministic order independent of input order, add a secondary key with `thenComparing`.

Example:

```java
Comparator<Task> byPriorityThenId =
        Comparator.comparingInt(Task::priority)
                .thenComparingInt(Task::id);
```

Order is decided by priority; only on ties is id compared. `thenComparingInt` only needs to invoke the second key extractor when the first comparator returns 0 per the combinator contract. This method remains applicable in modern Java versions.

### 3.2. Complete example: why can `TreeSet` "lose" elements?

Create file **`ComparatorTieDemo.java`**:

```java
import java.util.Comparator;
import java.util.List;
import java.util.TreeSet;

public class ComparatorTieDemo {
    record Task(int id, String name, int priority) {}

    public static void main(String[] args) {
        List<Task> tasks = List.of(
                new Task(3, "C", 2),
                new Task(1, "A", 1),
                new Task(2, "B", 2),
                new Task(4, "D", 2)
        );

        Comparator<Task> byPriority =
                Comparator.comparingInt(Task::priority);
        Comparator<Task> byPriorityThenId =
                byPriority.thenComparingInt(Task::id);

        System.out.println("Equal priority: "
                + byPriority.compare(tasks.get(0), tasks.get(2)));

        System.out.println("Stable ids: "
                + tasks.stream()
                        .sorted(byPriority)
                        .map(Task::id)
                        .toList());

        System.out.println("Tie ids: "
                + tasks.stream()
                        .sorted(byPriorityThenId)
                        .map(Task::id)
                        .toList());

        TreeSet<Task> prioritySet = new TreeSet<>(byPriority);
        prioritySet.addAll(tasks);
        System.out.println("Priority set: "
                + prioritySet.stream().map(Task::id).toList());

        TreeSet<Task> fullSet = new TreeSet<>(byPriorityThenId);
        fullSet.addAll(tasks);
        System.out.println("Tie set: "
                + fullSet.stream().map(Task::id).toList());
    }
}
```

Compile and run with Java 17+:

```bash
javac --release 17 ComparatorTieDemo.java
java ComparatorTieDemo
```

**Stdout:**

```text
Equal priority: 0
Stable ids: [1, 3, 2, 4]
Tie ids: [1, 2, 3, 4]
Priority set: [1, 3]
Tie set: [1, 2, 3, 4]
```

Interpretation:

1. The first two tasks compared on the `Equal priority` line are task id 3 and id 2, both priority 2, so `byPriority` returns 0.
2. `Stream.sorted(byPriority)` is **stable** because `tasks.stream()` is an ordered stream. After priority 1 (id 1), the priority 2 tasks retain their input order: id 3, id 2, id 4.
3. Adding `thenComparingInt(Task::id)` orders the priority 2 group as id 2, 3, 4.
4. `TreeSet` uses `compare == 0` to determine **element equivalence in the set**. `byPriority` treats the three priority-2 tasks as a single group, so the set retains only the first representative added (id 3).
5. `TreeSet` with the id tie-breaker comparator keeps all four tasks **in this dataset**, because all ids are unique.

**Important caveat:** `byPriorityThenId` is not automatically consistent with `Task.equals` for *all* possible `Task` objects. Two records with the same priority and id yet different names still have `compare == 0` and `equals == false`. If a comparator is used for a sorted set/map requiring full consistency with equality, define distinguishing keys matching domain invariants or design `equals/hashCode` with the same semantics. A unique id by business convention guarantees uniqueness only within data domains upholding that convention.

## 4. Comparator equality and `equals` — a TreeSet/TreeMap-specific issue

Per Java documentation, a comparator's ordering is **recommended to be consistent with equals**, though this is **not** a mandatory condition for using a comparator in sorting. A comparator can be a valid ordering while returning `compare(a, b) == 0` when `!a.equals(b)`.

For `TreeSet` and `TreeMap`, this affects **element/key identity**:

- `TreeSet.add(x)` may not add `x` if it compares equal to 0 against an existing element.
- `TreeMap.put(k, v)` may **overwrite the value of a key considered equivalent under the comparator** instead of inserting a new key.
- `size()`, `containsKey`/`contains`, and iteration depend on the comparator's equivalence; they do not behave like `HashMap`/`HashSet`, which rely on `equals/hashCode`.

Simple example:

```java
TreeSet<String> tags =
        new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
tags.add("java");
tags.add("JAVA");

System.out.println(tags.size()); // 1
```

This is a **code snippet inside a method** requiring `import java.util.TreeSet`. The two strings differ under `String.equals` yet compare equal to 0 under the case-insensitive comparator. This is **defined behavior** for `TreeSet` with that comparator, not a JVM bug.

**Crucial check:** If reusing one comparator for both sorting and sorted sets/maps, document explicitly **whether comparator equivalence defines data uniqueness**. If not, do not silently reuse a comparator that ignores fields needing distinction.

## 5. `null`: Distinguishing null **objects** from null **extracted keys**

This is a very common source of `NullPointerException`.

### 5.1. Objects in the list can be `null`

For instance, `List<Person>` contains a **null element**:

```java
Comparator<Person> byName =
        Comparator.comparing(Person::name);

Comparator<Person> nullObjectsLast =
        Comparator.nullsLast(byName);
```

This is a **snippet inside a class with `record Person(String name)`** and `Comparator` imported. `Comparator.nullsLast(byName)` wraps the comparator so that when **the entire Person object is null**, it is ordered after non-null objects. Two nulls compare equal.

However, `byName` can still throw NPE if **Person is non-null while `Person.name()` returns null**, because the name comparator was given no way to compare null keys.

### 5.2. Object is non-null, but the `name` key can be `null`

Use the `Comparator.comparing(keyExtractor, keyComparator)` overload and place the null policy on the **key comparator**:

```java
Comparator<Person> byNullableName =
        Comparator.comparing(
                Person::name,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
        );
```

This is a **snippet inside a class with `record Person(int id, String name)`**. A null `name` key is ordered after non-null keys; two null names compare equal to 0. To distinguish two persons who both lack a name, add a tie-breaker `thenComparingInt(Person::id)`.

### 5.3. When **both null layers** must be handled, wrap the entire comparator

Readable pattern:

```java
Comparator<Person> nonNullPeople =
        Comparator.comparing(
                Person::name,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
        ).thenComparingInt(Person::id);

Comparator<Person> allPeople =
        Comparator.nullsLast(nonNullPeople);
```

Here:

- `Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)` handles **null in the name field**.
- `thenComparingInt(Person::id)` distinguishes persons with equal names (including two null names).
- The outer `Comparator.nullsLast(nonNullPeople)` handles **null Person elements**.

**Wrapping order is critical:** If you write `Comparator.nullsLast(bySomeComparator).thenComparingInt(Person::id)`, when comparing two null objects the outer comparator returns 0, causing `thenComparingInt` to try reading `id` from null and throw NPE. To keep null objects safe, chain all key comparators **first**, then wrap with `nullsFirst`/`nullsLast` at the outermost layer last.

### 5.4. Runnable example: null in multiple places

Create file **`ComparatorNullDemo.java`**:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class ComparatorNullDemo {
    record Person(int id, String name) {}

    public static void main(String[] args) {
        List<Person> people = Arrays.asList(
                new Person(3, null),
                new Person(2, "bob"),
                new Person(1, "Ann"),
                new Person(4, null)
        );

        Comparator<Person> nonNullPeople = Comparator.comparing(
                Person::name,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
        ).thenComparingInt(Person::id);

        System.out.println("Null key ids: "
                + people.stream()
                        .sorted(nonNullPeople)
                        .map(Person::id)
                        .toList());

        List<Person> objects = Arrays.asList(
                new Person(5, "Zed"),
                null,
                new Person(6, "Alice")
        );

        Comparator<Person> nullObjectsLast =
                Comparator.nullsLast(nonNullPeople);

        System.out.println("Null object ids: "
                + objects.stream()
                        .sorted(nullObjectsLast)
                        .map(p -> p == null ? "null" : String.valueOf(p.id()))
                        .toList());

        System.out.println("Null before Bob: "
                + (Comparator.nullsFirst(String.CASE_INSENSITIVE_ORDER)
                        .compare(null, "bob") < 0));
    }
}
```

Run:

```bash
javac --release 17 ComparatorNullDemo.java
java ComparatorNullDemo
```

**Stdout:**

```text
Null key ids: [1, 2, 3, 4]
Null object ids: [6, 5, null]
Null before Bob: true
```

`Arrays.asList` here permits null elements and preserves encounter order. **`List.of(null, ...)` and `List.copyOf` disallow null elements**; using them to construct null-containing test data fails at list creation time before the comparator even runs.

### 5.5. Other null cases to test

- `Comparator.naturalOrder()` and `Comparator.reverseOrder()` do not accept null arguments when comparing.
- `Comparator.nullsFirst(cmp)` treats null as less than nonnull; `nullsLast(cmp)` treats null as greater than nonnull; two nulls compare equal to 0.
- If you pass **`null` as the inner comparator** to `nullsFirst(null)` / `nullsLast(null)`, all **non-null values are treated as peers**. This is API-defined behavior, yet rarely the order you actually want for a set/map.
- `Comparator.nullsLast(cmp).reversed()` reverses **the null policy too**, moving null to the front. If you only want to reverse non-null values while **still keeping null last**, use `Comparator.nullsLast(cmp.reversed())`.
- `TreeSet` and `TreeMap` have null policies depending on the comparator/implementation; never assume null keys/elements are permitted without a suitable comparator and tests.
- Non-null objects containing **different nullable fields** must still have each field handled by its own key comparator. There is no global `nullsLast` that automatically makes every nullable field safe.

## 6. Boundary integers: Avoid `a - b`

### 6.1. Wrong due to overflow

`Comparator<Integer> bad = (a, b) -> a - b;` looks plausible, yet `int` subtraction can overflow:

```java
int actual = Integer.MAX_VALUE - (-1);
// actual == Integer.MIN_VALUE, which is negative even though MAX_VALUE > -1
```

This is a **snippet inside a method**. The comparator above reports `Integer.MAX_VALUE` as coming **before** `-1`, contradicting arithmetic order. Worse, subtraction can break antisymmetry/transitivity across extreme boundary values.

**Prefer:**

```java
Comparator<Integer> safe = Integer::compare;
Comparator<Task> byPriority =
        Comparator.comparingInt(Task::priority);
```

The second line is a snippet inside a class with `Task::priority`. `Integer.compare` compares in integer order without subtraction overflow. `Comparator.comparingInt` uses primitive keys and fits when the primitive key itself cannot be `null`.

For `long` keys, use `Long.compare(a, b)` or `Comparator.comparingLong(...)`; do not write `(int)(longA - longB)`, which both overflows and narrows the type. For `double` keys, use `Double.compare` or `Comparator.comparingDouble(...)` instead of casting differences to `int`.

### 6.2. Extreme value example

```java
System.out.println("Wrong sign: "
        + (Integer.MAX_VALUE - (-1) < 0));
System.out.println("Correct sign: "
        + (Integer.compare(Integer.MAX_VALUE, -1) > 0));
```

This is a snippet inside a method; stdout:

```text
Wrong sign: true
Correct sign: true
```

`Wrong sign: true` proves subtraction overflowed: it yielded the **wrong** negative sign. `Correct sign: true` confirms a comparator using `Integer.compare` correctly determines MAX_VALUE > -1.

## 7. Floating-point: NaN, infinity, and signed zero

Direct comparison using `<` or `>` on `double` fails to form a total order when `NaN` is present. For example, `NaN < 1.0`, `NaN > 1.0`, and `NaN == 1.0` are all false. A comparator like:

```java
Comparator<Double> unsafe =
        (a, b) -> a < b ? -1 : a > b ? 1 : 0;
```

This is a **snippet inside a method** and should not be used for arbitrary `double`s: it treats `NaN` as equal to every number because both comparisons are false. That creates a `compare == 0` relation incompatible with comparisons against other elements, violating the Comparator contract.

**Use `Double.compare` or `Comparator.comparingDouble(...)`.** They provide a consistent order per Java rules:

| Pair | Comparison result under `Double.compare` |
| --- | --- |
| `-Infinity` vs. finite number | `-Infinity` precedes |
| Finite number vs. `+Infinity` | Finite number precedes |
| `+Infinity` vs. `NaN` | `+Infinity` precedes `NaN` |
| `-0.0` vs. `+0.0` | `-0.0` precedes `+0.0` |
| `NaN` vs. `NaN` | Treated as equal |
| `+0.0 == -0.0` via `==` operator | **true**, yet `Double.compare(-0.0, +0.0) < 0` |

If business logic disallows `NaN`/Infinity, **validate upfront** instead of assuming they never occur. `Double.compare`'s order is a defined API choice, not necessarily a domain-valid business rule for every measurement.

### 7.1. `BigDecimal`: compareTo can be 0 while equals is false

`new BigDecimal("1.0").compareTo(new BigDecimal("1.00")) == 0`, because their numerical values match. However, `BigDecimal.equals` also checks scale and returns false.

If both values are inserted into a `TreeSet<BigDecimal>` under natural ordering, the set may store only **one** element. In a stable sort, both remain; this is the fundamental difference between **sorting** and a **collection using a comparator to define equivalence**.

### 7.2. Runnable boundary-number example

Create file **`ComparatorNumericDemo.java`**:

```java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;
import java.util.TreeSet;

public class ComparatorNumericDemo {
    public static void main(String[] args) {
        System.out.println("Overflow wrong: "
                + (Integer.MAX_VALUE - (-1)));
        System.out.println("Integer.compare: "
                + Integer.compare(Integer.MAX_VALUE, -1));

        System.out.println("Signed zero: "
                + Double.compare(-0.0, +0.0));
        System.out.println("NaN last: "
                + (Double.compare(Double.NaN,
                        Double.POSITIVE_INFINITY) > 0));

        List<Double> values = Arrays.asList(
                Double.NaN, +0.0, Double.POSITIVE_INFINITY, -0.0
        );
        values.sort(Double::compare);
        System.out.println("Double order: " + values);

        BigDecimal x = new BigDecimal("1.0");
        BigDecimal y = new BigDecimal("1.00");
        System.out.println("Decimal compare zero: "
                + (x.compareTo(y) == 0));
        System.out.println("Decimal equals: " + x.equals(y));

        TreeSet<BigDecimal> decimals = new TreeSet<>();
        decimals.add(x);
        decimals.add(y);
        System.out.println("Decimal set size: " + decimals.size());
    }
}
```

Compile/run:

```bash
javac --release 17 ComparatorNumericDemo.java
java ComparatorNumericDemo
```

**Stdout:**

```text
Overflow wrong: -2147483648
Integer.compare: 1
Signed zero: -1
NaN last: true
Double order: [-0.0, 0.0, Infinity, NaN]
Decimal compare zero: true
Decimal equals: false
Decimal set size: 1
```

These are useful test cases for numeric comparators or keys like scores, prices, or numeric timestamps. For currency, `BigDecimal` resolves many decimal representation issues yet still needs a consistent **scale/equality policy** when used as a key in sorted collections.

## 8. The Comparator contract must be tested as properties

Beyond a few concrete examples, a valid Comparator must satisfy properties **across all elements in its supported data domain**:

### 8.1. Reflexivity of the comparison relation

For any valid object `a`: `compare(a, a) == 0`.

### 8.2. Sign antisymmetry

`signum(compare(a, b)) == -signum(compare(b, a))`.

Do not write raw integer `compare(a,b) == -compare(b,a)`: comparator results are not required to be ±1, and negating `Integer.MIN_VALUE` overflows. Use `Integer.signum` to compare signs per the contract.

### 8.3. Transitivity

If `compare(a, b) > 0` and `compare(b, c) > 0`, then `compare(a, c) > 0` must hold. The less-than branch follows symmetrically from the laws. If violated, sorting may behave erratically and some algorithms may throw `IllegalArgumentException`, yet **the runtime is not guaranteed to detect** a broken comparator.

### 8.4. Comparator-equal values must be substitutable in all other comparisons

If `compare(a, b) == 0`, then for all `z`, `signum(compare(a, z)) == signum(compare(b, z))`.

This rule is easily overlooked when building comparators with conditional special branches (e.g., one subset of data uses case-insensitive comparison while another uses case-sensitive comparison). Two elements treated as peers must have the **same comparison sign against any third element**.

### 8.5. Consistency with equals — test separately

Java documentation **recommends** (without forcing for all comparators) the equivalence:

```text
compare(a, b) == 0  <=>  a.equals(b)
```

If a comparator intentionally compares only one key (priority, case-insensitive name, BigDecimal price ignoring scale), this may be **false**. Document that decision explicitly and think carefully before passing the comparator to `TreeSet` or `TreeMap`.

## 9. Automated contract testing pattern on a small dataset

Create file **`ComparatorContractDemo.java`**. The check function below tests all pairs and triples within a finite sample set. This is **deterministic testing**, not a mathematical proof that the comparator works on all inputs.

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class ComparatorContractDemo {
    static <T> void check(
            List<T> samples,
            Comparator<? super T> cmp
    ) {
        for (T a : samples) {
            if (cmp.compare(a, a) != 0) {
                throw new AssertionError("reflexivity");
            }
            for (T b : samples) {
                int ab = Integer.signum(cmp.compare(a, b));
                int ba = Integer.signum(cmp.compare(b, a));
                if (ab != -ba) {
                    throw new AssertionError("antisymmetry");
                }

                for (T c : samples) {
                    int bc = Integer.signum(cmp.compare(b, c));
                    int ac = Integer.signum(cmp.compare(a, c));

                    if (ab > 0 && bc > 0 && ac <= 0) {
                        throw new AssertionError("transitivity");
                    }
                    if (ab == 0 && ac != bc) {
                        throw new AssertionError("equal-key substitution");
                    }
                }
            }
        }
    }

    public static void main(String[] args) {
        List<Integer> extreme = List.of(
                Integer.MIN_VALUE, -1, 0, 1, Integer.MAX_VALUE
        );
        check(extreme, Integer::compare);
        System.out.println("Integer comparator: PASS");

        List<Integer> nullable = Arrays.asList(null, -1, 0, 1);
        check(nullable,
                Comparator.nullsFirst(Comparator.naturalOrder()));
        System.out.println("Nullable comparator: PASS");

        Comparator<Integer> bad = (a, b) -> a - b;
        System.out.println("Wrong overflow sign: "
                + (bad.compare(Integer.MAX_VALUE, -1) < 0));
    }
}
```

Run:

```bash
javac --release 17 ComparatorContractDemo.java
java ComparatorContractDemo
```

**Stdout:**

```text
Integer comparator: PASS
Nullable comparator: PASS
Wrong overflow sign: true
```

**Why is this program valuable?**

- Testing `Integer.MIN_VALUE` and `Integer.MAX_VALUE` catches bugs that small numbers never reveal.
- Including `null` verifies whether a comparator claiming to be "nullsFirst" actually behaves as a total ordering over the given domain.
- Iterating over all triples has `O(n³)` complexity, reasonable for **small sample sets in unit tests**, though not something to run on millions of records.
- The code only prints `PASS` for comparators satisfying the conditions on the sample set. It **does not test consistency with `equals`** because that may be a design decision rather than a strict Comparator requirement.
- The `bad` comparator is demonstrated via its wrong sign on an extreme pair; do not run it in `sort` on production data.

When deeper testing is needed, use **property-based testing** (generating varied datasets including boundary elements), metamorphic testing, or randomized samples with fixed seeds. You must still review logic and invariants, because running many iterations cannot prove every case.

## 10. Testing hierarchical order and null data through a business example

An employee list needs:

1. Sort evaluation score descending.
2. On equal scores, sort by name ascending, putting null names last.
3. If still tied, sort by ID for consistent output ordering.

Comparator construction pattern (snippet inside a method, assuming `Employee` has `score()` returning `int`, `name()` returning `String`, and `id()` returning `long`):

```java
Comparator<Employee> employeeOrder =
        Comparator.comparingInt(Employee::score)
                .reversed()
                .thenComparing(
                        Employee::name,
                        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
                )
                .thenComparingLong(Employee::id);
```

Exact explanation:

- `reversed()` immediately after `comparingInt(score)` **reverses only the score portion** before attaching tie-breakers.
- `thenComparing(Employee::name, ...)` compares names only when scores tie.
- `nullsLast(String.CASE_INSENSITIVE_ORDER)` is a **null-key** policy, not for null Employees.
- `thenComparingLong(Employee::id)` is the secondary key if both score and name tie.
- If **null Employee elements** are also possible, wrap `Comparator.nullsLast(employeeOrder)` **after composing all keys**.

If you write:

```java
Comparator<Employee> different =
        Comparator.comparingInt(Employee::score)
                .thenComparing(Employee::name)
                .reversed();
```

then the trailing `reversed()` reverses the **entire multi-key order**, not just score. Different intents produce different outputs; tests must include equal-score data to catch mistakes.

### 10.1. Testing every form of key tie

For a multi-key comparator, include pairs with:

- Different scores → tests primary key.
- Equal score, different names → tests second key.
- Equal score, both names null → tests ID key.
- Equal score, same letters differing in case → under case-insensitive comparator, tests tie-breaker.
- All comparator keys equal → tests stable sort behavior or uniqueness in sorted collections.

Do not test only "everyone has a different score", because `thenComparing` could be completely broken while unit tests stay green.

## 11. Strings, Unicode, and business rules

### 11.1. Case-sensitive vs. case-insensitive

`String::compareTo` is case-sensitive per `String` sorting rules, not **natural linguistic semantics**. `String.CASE_INSENSITIVE_ORDER` ignores many case differences per Java rules, yet **is not a full localized linguistic order** for every locale and Unicode case.

Example:

```java
Comparator<String> insensitive = String.CASE_INSENSITIVE_ORDER;

System.out.println(insensitive.compare("Java", "java") == 0);
// true
```

This is a snippet inside a method requiring `import java.util.Comparator`. A `TreeSet<String>` using this comparator treats two strings differing only in case as the same key. If that is the *exact* uniqueness definition for code names, it is acceptable; otherwise, another tie-breaker is needed.

### 11.2. Locales and real-world data

For human names, addresses, or multilingual data, sorting may need to follow a chosen locale's rules. `java.text.Collator` remains available in Java SE for building locale-aware comparators, yet must be configured and tested against concrete Unicode strings, diacritics, and desired normalization rules.

Do not assume the server's default ordering satisfies every country's requirements. When using a locale-based comparator, pin the locale and rules in the application contract to avoid shifting with environment settings. For special Unicode characters/objects, explicit input normalization may be needed per business rules.

## 12. Other boundary scenarios

### 12.1. Empty data and single-element lists

Sorting an empty or single-element list does not prove a comparator is correct: the comparator may never be invoked. Therefore, always include tests with **two out-of-order elements**, **two equal-key elements**, and **three elements to verify transitivity**.

### 12.2. Mutable keys in TreeSet/TreeMap

Do not base a comparator on a field **that can change while the element resides in a sorted collection**. If an object's priority is mutated after insertion into a `TreeSet`, the tree does not rebalance itself, causing `contains/remove` and iteration order to fall out of sync with the comparator. The safe approach is using immutable keys or removing under the old state, updating, and re-inserting in a controlled workflow.

### 12.3. Is the order stable?

- `List.sort` and `Arrays.sort(Object[], comparator)` guarantee **stability**.
- `Stream.sorted(comparator)` is stable when the stream has an **encounter order**; for **unordered streams**, stability is not guaranteed.
- `TreeSet`/`TreeMap` are structures governed by comparator ordering; they are not "stable sorts keeping all elements when the comparator returns 0".
- `HashSet`/`HashMap` do not use Comparators for uniqueness and offer no iteration order guarantee like `TreeSet`/`TreeMap`.
- Do not treat "stable sort preserves tie order" as the output ordering policy for distributed paginated systems if data arrives from multiple sources in unstable order. When stable pagination is required, add a deterministic secondary key such as ID and enforce the needed invariants.

### 12.4. Comparators relying on external state

For example, a comparator reading a priority `Map` that another thread updates during sorting: a single object may be evaluated differently across `compare` calls, breaking ordering consistency mid-sort. Take a stable snapshot or base the comparator on properties immutable for the duration of the sort.

### 12.5. Avoid treating comparator numeric returns as distances

`compare(a,b)` carries only negative, zero, or positive sign meaning. Do not take the absolute value of the result to say "how many points a differs from b" or compute distance. If a distance metric is needed, compute it from the numeric properties using a dedicated formula handling overflow/precision.

## 13. Recommended test suite for production scenarios

A practical test suite for a business comparator can be structured as:

| Test group | Example assertion |
| --- | --- |
| Primary key | `compare(low, high) < 0` |
| Equal keys | `compare(samePrimaryA, samePrimaryB) == 0` when no tie-breaker |
| Tie-breaker | `compare(samePrimaryLowerId, samePrimaryHigherId) < 0` |
| Reflexivity | `compare(x, x) == 0` |
| Antisymmetry | `signum(ab) == -signum(ba)` |
| Transitivity | If a ≤ b and b ≤ c then a ≤ c |
| Equal-key substitution | If a ~ b then for all c, both comparisons with c have the same sign |
| Null object | Outermost comparator wrapper or contract-expected error |
| Null field | `comparing(keyExtractor, nullsFirst/Last(...))` |
| Two null keys | Do two null fields proceed to compare the secondary key? |
| Overflow | `MIN_VALUE` and `MAX_VALUE` |
| Floating point | `-0.0`, `+0.0`, `NaN`, `±Infinity` |
| Text equivalence | `"abc"` vs `"ABC"`, Unicode text per contract |
| Sorted collection | Does `TreeSet`/`TreeMap` collapse keys unintentionally? |
| Stable sort | For equal keys, does an ordered source preserve relative order? |
| Mutability | Are key objects immutable throughout their lifetime in the tree? |

**Tests should be automated at two levels:** (a) direct comparator tests on concrete samples and properties, and (b) integration tests with `List.sort` / `Stream.sorted` / `TreeSet` / `TreeMap` matching actual production usage. A valid comparator on elements may still be unsuitable for data **uniqueness** goals.

## 14. Common pitfalls to avoid

1. **Testing only distinct keys:** fails to test `thenComparing` or tie handling.
2. **Assuming `compare == 0` always means `equals == true`:** the two concepts are not equivalent if the comparator inspects only a subset of fields.
3. **Using a Comparator with many key ties in a TreeSet and wondering why elements disappear:** the set uses the comparator as its equivalence relation.
4. **Forgetting a tie-breaker when needing source-independent deterministic output:** stable sorting still depends on initial order for tied elements.
5. **Wrapping only `Comparator.nullsLast(byName)` when key name is null:** the outer wrapper handles null **objects**, not null **fields**.
6. **Handling only null keys when the list contains null objects:** the key extractor can still throw NPE.
7. **Wrapping nullsLast before thenComparing and passing two null objects:** the secondary comparator may run on null.
8. **Forgetting that `nullsLast(cmp).reversed()` moves null to the front:** reverse inside the inner comparator when you want null to stay last.
9. **Using `nullsFirst(null)` thinking non-null objects are compared naturally:** per the API, they are all treated as peers.
10. **Using `(a,b) -> a-b` for integers:** overflows on boundary data and corrupts ordering.
11. **Using `(int)(longA-longB)` for timestamps:** overflow/narrowing corrupts order; use `Long.compare`.
12. **Using `<`/`>` for doubles and treating NaN as equal to everything:** violates ordering laws; use `Double.compare`.
13. **Overlooking `-0.0` and `+0.0`:** `Double.compare` distinguishes them even though `==` does not.
14. **Assuming `BigDecimal.compareTo` == 0 implies `equals` is true:** scales can differ; sorted sets/maps may merge keys that differ under equals.
15. **Testing with `List.of(null, ...)`:** fails when constructing the list, without proving the comparator is null-safe.
16. **Asserting the exact negative integer returned by compare:** the contract specifies only sign.
17. **Using non-transitive comparator logic:** can produce unreliable sorts; the JVM is not guaranteed to catch every bug.
18. **Mutating an object inside TreeSet after insertion:** the comparator sees the new key while the tree does not rebalance.
19. **Reading mutable external state inside a comparator during sorting:** can evaluate the same pair differently at different times.
20. **Using a locale-sensitive comparator without pinning the locale:** output may violate application consistency contracts.

## 15. Self-check questions

1. Two tasks with different IDs but equal priority are compared by `Comparator.comparingInt(Task::priority)`: what is the `compare` result? Does `equals` necessarily match?
2. Why does `Stream.sorted` keep both equal-priority tasks while a `TreeSet` using that comparator keeps only one?
3. When is `thenComparingInt(Task::id)` needed? What must still be ensured if the comparator is used in a TreeSet?
4. Is `Comparator.nullsLast(Comparator.comparing(Person::name))` safe when `Person` is non-null but `name` is null?
5. Why can `Comparator.nullsLast(cmp).thenComparingInt(Person::id)` throw NPE when comparing two null elements?
6. Why does `(a,b) -> a-b` fail for `Integer.MAX_VALUE` and `-1`?
7. Is `Double.compare(-0.0, +0.0)` negative or positive? Is `Double.compare(Double.NaN, Double.POSITIVE_INFINITY)` negative or positive?
8. `new BigDecimal("1.0").compareTo(new BigDecimal("1.00"))` equals 0, yet what does `equals` return?
9. What are the three most important Comparator contract laws? If `compare(a,b)==0`, what relation must hold with a third element c?
10. Why shouldn't a mutable field be used as a comparator key for an object already inside a TreeSet?

**Hints:** (1) 0, not necessarily equal under equals. (2) sort keeps elements whereas TreeSet defines equivalence via the comparator. (3) when ties must be broken; uniqueness/equality must also satisfy domain rules. (4) not yet; a null key comparator is needed. (5) the secondary comparator may access a field on null after the first comparator returns 0. (6) overflow. (7) negative and positive. (8) false due to scale. (9) sign antisymmetry, transitivity, equal-key substitution. (10) the tree does not restructure itself after the key changes.

**Conclusion:** Testing a Comparator goes beyond checking that two distinct numbers sort in the right direction. You must test **equal keys**, distinguish `compare == 0` from `equals`, explicitly specify **null objects and null extracted keys**, include **numeric limits and special floating-point values**, and verify ordering laws across **pairs/triples**. When a comparator is used in `TreeSet`/`TreeMap`, `compare == 0` also determines whether elements/keys are merged, so design equivalence according to business semantics.

## Official documentation (APIs still supported on modern JDKs)

- `Comparator<T>` — ordering contract, `comparing`, `thenComparing`, `nullsFirst`, `nullsLast`, `reversed`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html
- `TreeSet` — relationship of `compare == 0` with uniqueness and equals: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html
- `TreeMap` — comparator governing key ordering and equivalence: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html
- `List.sort` — stable sort: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html
- `Arrays.sort` — stable sorting for object arrays: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html
- `Stream.sorted` — stability for ordered streams: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- `Double.compare` — NaN and signed zero rules: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html
- `BigDecimal.compareTo` and `equals`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html
