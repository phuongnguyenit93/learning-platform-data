# Comparator.nullsFirst, nullsLast, and Null-Handling Policies in Java

## 1. Why define a null policy before sorting?

In real-world data, a list may contain **null elements** or valid objects whose **sort key is null**. For example: a list of names with a null entry; an existing employee whose `name` field has not been entered; an order without a `deliveryDate` yet.

Simply calling `Comparator.naturalOrder()` or `Comparator.comparing(Person::getName)` without accounting for missing data can cause a `NullPointerException` during sorting. Java provides two standard factory methods to express null ordering explicitly:

- **`Comparator.nullsFirst(otherComparator)`**: null is treated as **less than** all non-null values, placing it before them when sorting ascending.
- **`Comparator.nullsLast(otherComparator)`**: null is treated as **greater than** all non-null values, placing it after them when sorting ascending.

These two methods were introduced in Java 8 and **remain official APIs in modern Java**. They do not decide for the business logic what null means: the data designer must choose an appropriate **null policy**.

**Lesson objectives:** understand comparison ordering, distinguish null elements from null properties, combine `comparing`/`thenComparing`, sort descending while keeping nulls last, avoid `TreeSet`/`TreeMap` pitfalls, and know when to **reject or filter null data** rather than trying to sort it.

## 2. Reviewing the Comparator contract

`Comparator<T>` defines ordering between two values of type `T` via:

```java
// Illustrative API signature; not a standalone program.
int compare(T left, T right);
```

Per the contract:

- **Negative** result: `left` precedes `right`.
- **0** result: `left` and `right` are equivalent **in ordering** under that comparator.
- **Positive** result: `left` follows `right`.

Never assume a comparator must return strictly `-1`, `0`, or `1`; rely solely on the **sign** of the return value.

A valid comparator must uphold constraints such as **sign antisymmetry**, **transitivity**, and consistency with values it considers equal. For example, if `a < b` and `b < c`, it must follow that `a < c`. These rules are critical for sorting algorithms and tree-based structures.

### 2.1. Can a Comparator accept null?

Yes, **if the comparator implementation supports it**. `Comparator` permits null-handling policies, though many common comparators reject null:

```java
// Illustrative snippet.
Comparator<String> natural = Comparator.naturalOrder();
Comparator<String> reverse = Comparator.reverseOrder();
```

`natural.compare(null, "An")` throws `NullPointerException`; `reverseOrder` likewise does not compare null safely.

The fact that a `List<String>` can store a null element does not mean a comparator used to sort that list automatically handles null. **A collection's ability to hold null** and **a comparator's ability to compare null** are two separate contracts.

## 3. nullsFirst and nullsLast: exact semantics

API signatures:

```java
static <T> Comparator<T> nullsFirst(
    Comparator<? super T> comparator
);

static <T> Comparator<T> nullsLast(
    Comparator<? super T> comparator
);
```

These methods create a comparator that **wraps** an existing comparator. When a null appears, the wrapper handles it immediately without requiring the inner comparator to understand null. When **both values are non-null**, the inner comparator decides the order.

### 3.1. Comparison table

Assume the inner comparator is `Comparator.naturalOrder()`:

| Compared pair | `nullsFirst` | `nullsLast` |
| --- | --- | --- |
| `null` vs `null` | `0`: equivalent | `0`: equivalent |
| `null` vs `"An"` | Negative: null first | Positive: null last |
| `"An"` vs `null` | Positive: "An" after | Negative: "An" before |
| `"An"` vs `"Binh"` | Uses natural order | Uses natural order |
| `"Binh"` vs `"An"` | Uses natural order | Uses natural order |

Sample data: `["Zoe", null, "An", null, "Binh"]`.

```text
Comparator.nullsFirst(naturalOrder()):
[null, null, An, Binh, Zoe]

Comparator.nullsLast(naturalOrder()):
[An, Binh, Zoe, null, null]
```

Worth emphasizing: `nullsFirst` does not automatically sort alphabetically without a suitable inner comparator. It only establishes the position of null **relative to non-null values**; the inner comparator is responsible for comparing the remaining values.

### 3.2. Special case: the inner comparator argument can be null

The Javadoc permits:

```java
// Illustrative snippet.
Comparator<String> c = Comparator.nullsFirst(null);
```

When the inner comparator is `null`:

- Two null elements are considered equal.
- Null always precedes non-null values.
- **All non-null values are considered equal in ordering**, i.e., `c.compare("An", "Zoe") == 0`.

This is completely different from `Comparator.nullsFirst(Comparator.naturalOrder())`: the latter **still** sorts non-null strings in natural order.

Passing a `null` inner comparator is valid API behavior, yet **should not be done accidentally**. It can have severe consequences in `TreeSet` or `TreeMap`, where `compare(a,b)==0` directly governs whether two elements/keys are treated as duplicates.

## 4. Example 1 — sorting null first and null last

Create file **NullPlacementDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class NullPlacementDemo {
    public static void main(String[] args) {
        List<String> source = Arrays.asList(
            "Zoe", null, "An", null, "Binh"
        );

        List<String> first = new ArrayList<>(source);
        List<String> last = new ArrayList<>(source);

        first.sort(
            Comparator.nullsFirst(Comparator.naturalOrder())
        );

        last.sort(
            Comparator.nullsLast(Comparator.naturalOrder())
        );

        System.out.println("first=" + first);
        System.out.println("last=" + last);

        Comparator<String> c =
            Comparator.nullsFirst(String::compareTo);

        System.out.println("bothNull=" +
            c.compare(null, null));

        System.out.println("nullBefore=" +
            (c.compare(null, "An") < 0));
    }
}
```

Using JDK 17+ (the relevant APIs have existed since Java 8):

```bash
javac NullPlacementDemo.java
java NullPlacementDemo
```

Output:

```text
first=[null, null, An, Binh, Zoe]
last=[An, Binh, Zoe, null, null]
bothNull=0
nullBefore=true
```

**Explanation:**

1. Two copies `first` and `last` are created to compare both policies without mutating `source`.
2. `nullsFirst(naturalOrder())` moves nulls to the front while remaining strings follow natural order.
3. `nullsLast(naturalOrder())` moves nulls to the end while non-null strings follow natural order.
4. `c.compare(null, null) == 0` because two nulls are considered equal.
5. `c.compare(null, "An") < 0` because null is defined to precede every non-null value.

**Be careful when initializing lists:** `Arrays.asList(...)` and `new ArrayList<>(...)` in the example can hold null. Conversely, `List.of(...)` (Java 9+) **does not accept null elements**; passing null to that factory method throws `NullPointerException` at list creation time, before sorting even begins.

## 5. Null policy: must be chosen by business logic

`nullsFirst` and `nullsLast` are technical tools, **not a business standard applicable to every dataset**. A system should clearly define what null means, where it is permitted, and how to respond.

| Policy | When appropriate | Implementation |
| --- | --- | --- |
| **Reject** | Mandatory fields: ID, transaction code, required classification key | Validate input, `Objects.requireNonNull`, report clear error cause |
| **Omit** — drop null records from result | Reports processing only present values where dropping missing records is allowed | `filter(Objects::nonNull)` before `sorted` |
| **Null first** | UI wants to group unentered data at the top for follow-up | `Comparator.nullsFirst(comparator)` |
| **Null last** | UI wants complete records first, missing-data items at the end | `Comparator.nullsLast(comparator)` |
| **Null key first/last** | Object exists, but a sort property may be absent | `Comparator.comparing(extractor, nullsLast(keyComparator))` |
| **Normalize/derive** | Domain has an explicit meaningful default value | Normalize data before sorting per documented rules |
| **Distinguish error vs absence** | Missing data and system error are distinct states | Use a result type or validation with reason, not just null |

For instance, `deliveryDate == null` may mean "not yet scheduled". If a UI wants scheduled orders first, **nullsLast** is usually fitting. Yet if the screen is meant for handling **unscheduled** orders, **nullsFirst** may be more accurate.

**Do not assign fake defaults like `1970-01-01` or `0` merely to avoid null if that misrepresents business meaning**. Such a workaround turns missing data into bogus valid data, corrupting downstream reports.

### 5.1. Three situations to distinguish

1. **Null element:** `List<Person>` has an entry whose `Person` reference itself is `null`.
2. **Null sort key:** `Person` is a valid object, but `person.name() == null`.
3. **Non-null invalid data:** strings `""` or `"   "` are not null, yet may fail valid name rules.

`Comparator.nullsLast(...)` handles the first or second **depending on where you place it**. It does not convert empty strings to null, nor does it validate the entire record.

## 6. Null in a property: using comparing(keyExtractor, keyComparator)

A common mistake is when the object is non-null, but the extracted sort key can be null.

Suppose:

```java
// Illustrative snippet: employee is non-null, but email can be null.
Comparator<Employee> byEmail = Comparator.comparing(
    Employee::email
);
```

If `email()` returns null and the comparator relies on `String`'s natural order, comparing against another string throws `NullPointerException`.

Correct approach:

```java
// Illustrative snippet.
Comparator<Employee> byEmail = Comparator.comparing(
    Employee::email,
    Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
);
```

Here:

- `Employee::email` **is allowed to return null**.
- `Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)` compares **String keys**, not Employee objects.
- Two null keys are considered equal at this comparison step; another criterion can be added to break ties.

### 6.1. Chaining thenComparing to resolve ties

If two employees share the same name or differ only in case, a case-insensitive name comparator returns `0`. We can append an ID key:

```java
// Illustrative code.
Comparator<Employee> comparator = Comparator
    .comparing(Employee::name,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))
    .thenComparingInt(Employee::id);
```

`thenComparingInt` checks ID only when the name criterion returns 0. Adding ID (assuming unique IDs) creates a finer-grained order and avoids unintentionally treating two different employees as the same ordering key.

### Example 2 — NullableKeyDemo.java

Create file **NullableKeyDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class NullableKeyDemo {
    static final class Employee {
        private final int id;
        private final String name;

        Employee(int id, String name) {
            this.id = id;
            this.name = name;
        }

        int id() {
            return id;
        }

        String name() {
            return name;
        }

        @Override
        public String toString() {
            return id + ":" + name;
        }
    }

    public static void main(String[] args) {
        List<Employee> employees = new ArrayList<>(Arrays.asList(
            new Employee(3, "ana"),
            new Employee(2, null),
            new Employee(1, "ANA"),
            new Employee(4, "bob")
        ));

        Comparator<Employee> byName = Comparator
            .comparing(
                Employee::name,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
            )
            .thenComparingInt(Employee::id);

        employees.sort(byName);

        System.out.println("employees=" + employees);
    }
}
```

```bash
javac NullableKeyDemo.java
java NullableKeyDemo
```

Output:

```text
employees=[1:ANA, 3:ana, 4:bob, 2:null]
```

**Explanation of output:**

- The name values `"ANA"` and `"ana"` are treated as equal by `String.CASE_INSENSITIVE_ORDER`, so `thenComparingInt` uses ID and puts employee ID `1` before ID `3`.
- `"bob"` follows the `ana` group.
- Employee ID `2` has a null name and goes last, even though ID `2` is smaller than ID `4`, because ID is a **secondary criterion**.
- No `Employee` is null in this list; only the **name key** contains null.

**Note:** `String.CASE_INSENSITIVE_ORDER` uses `String`'s case-insensitive comparison rules, not locale-aware linguistic collation for every country. When user-facing natural language order is required, consider `Collator` with the proper locale and clarify business expectations.

## 7. Null objects and null keys: two layers of handling needed

The most important distinction when writing an object Comparator:

```java
// Safe for null NAME only when the Person object itself is non-null.
Comparator<Person> byName = Comparator.comparing(
    Person::name,
    Comparator.nullsFirst(String.CASE_INSENSITIVE_ORDER)
);
```

If the `Person` element itself is null, `Person::name` cannot run on it. The inner key comparator **is not enough**.

A comparator handling **both layers**:

```java
// Illustrative code: null Person last; null name on Person first.
Comparator<Person> safe = Comparator.nullsLast(
    Comparator.comparing(
        Person::name,
        Comparator.nullsFirst(String.CASE_INSENSITIVE_ORDER)
    ).thenComparingInt(Person::id)
);
```

- **Outer layer:** `Comparator.nullsLast(...)` checks **the entire Person object**. If Person is null, it goes to the end and the key extractor is not called.
- **Inner layer:** `Comparator.nullsFirst(...)` checks **the name key** extracted from a Person known to be non-null.
- **Secondary criterion:** `thenComparingInt(Person::id)` resolves two Persons with tied names, including two null names.

Therefore, which layer you wrap at **changes the policy**; it is not merely a stylistic choice.

### Example 3 — NullElementAndKeyDemo.java

Create file **NullElementAndKeyDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class NullElementAndKeyDemo {
    static final class Person {
        private final int id;
        private final String name;

        Person(int id, String name) {
            this.id = id;
            this.name = name;
        }

        int id() {
            return id;
        }

        String name() {
            return name;
        }

        @Override
        public String toString() {
            return id + ":" + name;
        }
    }

    public static void main(String[] args) {
        List<Person> values = new ArrayList<>(Arrays.asList(
            new Person(1, "Bob"),
            null,
            new Person(2, null),
            new Person(3, "Alice")
        ));

        Comparator<Person> byName = Comparator.nullsLast(
            Comparator.comparing(
                Person::name,
                Comparator.nullsFirst(String.CASE_INSENSITIVE_ORDER)
            ).thenComparingInt(Person::id)
        );

        values.sort(byName);
        System.out.println("objectsAndKeys=" + values);
    }
}
```

```bash
javac NullElementAndKeyDemo.java
java NullElementAndKeyDemo
```

Output:

```text
objectsAndKeys=[2:null, 3:Alice, 1:Bob, null]
```

**Reading the policy accurately:**

1. `Person(2, null)` is a valid object whose name key is null. The inner `nullsFirst` key comparator places it at the front **within the non-null Person group**.
2. `Person(3, "Alice")` and `Person(1, "Bob")` are sorted by name.
3. The `null` element (no Person object) is placed at the very end by the outer `nullsLast`.
4. If the outer wrapper is omitted, hitting the null element during sorting causes `Person::name` to throw NPE.
5. If the inner wrapper is omitted, comparing a null name with a non-null name causes an ordinary string comparator to throw NPE.

This is a classic illustration of the **difference between a null object value and a null property on an object**.

## 8. Sorting descending while keeping nulls at the end

Many applications want numbers/dates **descending** while still keeping null values at the end. Two similar-looking snippets produce **different** results:

```java
// Right when you want NON-NULL descending, NULL still at the end.
Comparator<Integer> descendingNullLast =
    Comparator.nullsLast(Comparator.reverseOrder());

// Different from goal: reverses the entire comparator including nullsLast.
Comparator<Integer> reversedWhole =
    Comparator.nullsLast(Comparator.<Integer>naturalOrder())
              .reversed();
```

`reversed()` **flips the sign of the entire comparison result**, reversing not just non-null order but also null placement.

On `[null, 5, 2, null, 8]`:

```text
nullsLast(reverseOrder())           -> [8, 5, 2, null, null]
nullsLast(naturalOrder()).reversed() -> [null, null, 8, 5, 2]
```

**Rule:** If the business policy is "nulls always last" whether ascending or descending, place `nullsLast` **outside the comparator describing non-null order**; do not reverse the null-handling wrapper itself.

### Example 4 — ReversalDemo.java

Create file **ReversalDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class ReversalDemo {
    public static void main(String[] args) {
        List<Integer> source = Arrays.asList(
            null, 5, 2, null, 8
        );

        List<Integer> keepLast = new ArrayList<>(source);
        keepLast.sort(
            Comparator.nullsLast(Comparator.reverseOrder())
        );

        List<Integer> reverseWhole = new ArrayList<>(source);
        reverseWhole.sort(
            Comparator.nullsLast(
                Comparator.<Integer>naturalOrder()
            ).reversed()
        );

        System.out.println("descNullLast=" + keepLast);
        System.out.println("reverseWhole=" + reverseWhole);
    }
}
```

```bash
javac ReversalDemo.java
java ReversalDemo
```

Output:

```text
descNullLast=[8, 5, 2, null, null]
reverseWhole=[null, null, 8, 5, 2]
```

In tables showing revenue, scores, or timestamps, choosing non-null order and null placement should be **two independent decisions**. Reversing the whole comparator is right **only when you truly want to reverse the null policy too**.

## 9. Filtering, rejecting, or normalizing nulls before sorting

Not every sorted output needs to keep null elements. Sometimes business logic requires processing only truly valid values.

### 9.1. Filter before sorted

```java
// Illustrative code: input is a List<String> that may contain null.
List<String> result = input.stream()
    .filter(Objects::nonNull)
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .sorted(String.CASE_INSENSITIVE_ORDER)
    .collect(Collectors.toList());
```

- `Objects::nonNull` drops **the null elements themselves**.
- `trim` strips leading/trailing whitespace.
- `filter(s -> !s.isEmpty())` also drops strings that become empty after normalization.
- `sorted` does not need `nullsLast` because null elements have already been removed.

**However:** if null in the data is a mandatory error that must be reported, silent filtering hides bugs. Filtering is appropriate only when business rules **permit discarding missing values**.

### 9.2. Reject invalid data

You can check using `Objects.requireNonNull(value, "message")`. If the value is null, it throws `NullPointerException` with a clear message. At an input boundary, a project may choose a custom business exception instead of NPE; the core point remains **detecting early and declaring the data contract openly**.

### Example 5 — NullPolicyDemo.java

Create file **NullPolicyDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public class NullPolicyDemo {
    public static void main(String[] args) {
        List<String> raw = Arrays.asList(
            " beta ", null, "Alpha", " ", "gamma"
        );

        List<String> cleaned = raw.stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .sorted(String.CASE_INSENSITIVE_ORDER)
            .collect(Collectors.toList());

        System.out.println("normalized=" + cleaned);

        System.out.println("containsNull=" +
            raw.stream().anyMatch(Objects::isNull));

        try {
            raw.forEach(v ->
                Objects.requireNonNull(v, "name required"));
        } catch (NullPointerException e) {
            System.out.println("reject=" + e.getMessage());
        }
    }
}
```

```bash
javac NullPolicyDemo.java
java NullPolicyDemo
```

Output:

```text
normalized=[Alpha, beta, gamma]
containsNull=true
reject=name required
```

**Analysis:** on the same data source, the "filter out nulls" policy yields three valid names, whereas the "reject nulls" policy catches the error. The two branches are **not equivalent in business semantics**. When building an API, choose one branch per requirements and document it for callers rather than substituting them arbitrarily.

### 9.3. Data normalization boundaries

Null, empty strings, whitespace-only strings, and special codes like `"UNKNOWN"` are **different** states. If the system needs to merge them, an explicit rule is needed; do not assume `Comparator.nullsLast` automatically resolves all forms of missing data.

When data comes from a database, also distinguish SQL `ORDER BY ... NULLS LAST` semantics from Java comparator semantics: the concrete behavior of each system must be aligned at the boundary. Do not assume database null ordering defaults match Java.

## 10. Relationship between Comparator, List.sort, and Stream.sorted

Null-safe comparators work with many current APIs:

```java
// Illustrative code: values is a List<String> that may contain null.
Comparator<String> cmp =
    Comparator.nullsLast(Comparator.naturalOrder());

// Option 1: Sort in place on a modifiable list.
values.sort(cmp);

// Option 2: Produce a result list without modifying the source collection.
List<String> sorted = values.stream()
    .sorted(cmp)
    .collect(Collectors.toList());
```

**Differences:**

- `List.sort(cmp)` sorts **the list itself**; it may fail if the list does not support element updates, such as an unmodifiable list.
- `Stream.sorted(cmp)` is an intermediate operation building a sorted pipeline; sorting runs when a terminal operation executes. It does not mutate the source list.
- `Collections.sort(list, cmp)` is another valid supported API, though with `List.sort` available, calling it directly on the list is often clearer.
- `Arrays.sort(array, cmp)` is for object arrays. Comparator overloads do not apply to primitive arrays like `int[]`.

### 10.1. Sort stability

For a given **List** and comparator, `List.sort` is specified to be **stable**: elements treated as equal by the comparator do not have their relative order inverted by that sort. `Stream.sorted` is also stable for **ordered streams**; for unordered streams, there is no equivalent stability guarantee.

For instance, if the comparator only compares names case-insensitively, `"ANA"` and `"ana"` are treated as equal. Stable sorting preserves their relative order, yet it **is no substitute** for using `thenComparing` when business logic requires a meaningful secondary order.

**Do not rely on a specific run to infer the order of a `HashSet` or unordered sources.** If order is a requirement, use an ordered source and a comparator fully expressing the rules.

## 11. Major pitfall: nullsFirst(null) and TreeSet/TreeMap

`TreeSet` and `TreeMap` use a comparator not just for display ordering, but also to **determine equivalence of elements/keys**. When a comparator returns `0` for two objects, the tree structure considers them the same key position in the ordering.

Because `Comparator.nullsFirst(null)` treats **all non-null values as equal**, using it as a TreeSet comparator can lose data.

### Example 6 — TreeSetPitfallDemo.java

Create file **TreeSetPitfallDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.TreeSet;

public class TreeSetPitfallDemo {
    public static void main(String[] args) {
        Comparator<String> allNonNullEqual =
            Comparator.nullsFirst(null);

        List<String> list = new ArrayList<>(Arrays.asList(
            "beta", null, "alpha", "gamma"
        ));
        list.sort(allNonNullEqual);

        System.out.println("stableList=" + list);

        TreeSet<String> set = new TreeSet<>(allNonNullEqual);
        set.add("alpha");
        set.add("beta");
        set.add(null);

        System.out.println("set=" + set);
        System.out.println("setSize=" + set.size());
    }
}
```

```bash
javac TreeSetPitfallDemo.java
java TreeSetPitfallDemo
```

Output:

```text
stableList=[null, beta, alpha, gamma]
set=[null, alpha]
setSize=2
```

**Why does the list have four elements while the set has only two?**

- In `list.sort`, all non-null strings compare as `0`, so stable sorting keeps `beta, alpha, gamma` in order within the non-null group. Null moves to the front.
- In `TreeSet`, after adding `"alpha"`, `"beta"` is compared and returns `0`; the set considers it already present and **does not add it**.
- `null` is accepted by the comparator and differs from non-null values, so it is present as a distinct key.
- The total count `2` is a consequence of the ordering contract, not TreeSet "dropping items randomly".

To keep all distinct non-null values ordered naturally, use:

```java
// Illustrative snippet.
Comparator<String> correct =
    Comparator.nullsFirst(Comparator.naturalOrder());
```

**Similar warning** for `Comparator.comparing(..., String.CASE_INSENSITIVE_ORDER)`: two strings differing only in case compare equal under the comparator while differing under `String.equals`. If you pass a comparator inconsistent with equals to `TreeSet`/`TreeMap`, understand and document the corresponding "duplicate key" policy.

### 11.1. TreeMap and null keys

A `TreeMap` using a comparator that **accepts null** can support a null key according to the comparator's ordering. Conversely, a `TreeMap` using ordinary natural ordering does not accept null keys.

Conceptual example:

```java
// Illustrative code, not a standalone program.
Map<String, Integer> counts = new TreeMap<>(
    Comparator.nullsLast(Comparator.naturalOrder())
);

counts.put(null, 1);
counts.put("A", 2);
```

However, allow null keys only if **business logic genuinely considers null a valid key**. Even if the comparator permits null, map methods and surrounding wrappers/processing code must still be evaluated under their own contracts.

## 12. Comparator.comparingInt, null, and primitive values

`Comparator.comparingInt(ToIntFunction<T>)` is convenient when keys are primitive `int`. Yet if the underlying property is a nullable `Integer` and gets auto-unboxed to `int`, extracting a null key throws `NullPointerException`.

Risky pattern:

```java
// Illustrative snippet; age() returns a nullable Integer.
Comparator<Person> byAge =
    Comparator.comparingInt(p -> p.age()); // null -> NPE via unboxing
```

If age can be null and records must be kept:

```java
// Correct illustrative code for non-null Person, nullable age.
Comparator<Person> byAge = Comparator.comparing(
    Person::age,
    Comparator.nullsLast(Comparator.<Integer>naturalOrder())
);
```

Now the key stays typed as `Integer`, allowing the null-safe comparator to handle null. You can also wrap `Comparator.nullsLast(...)` **on the outside** if `Person` objects themselves in the list may be null.

**Do not use arbitrary sentinel values** (such as `Integer.MAX_VALUE` or `-1`) as placeholders for null if that value could be valid business data. Doing so alters ordering and blurs the distinction between "missing data" and "real value".

### 12.1. Do not write Comparators using arbitrary subtraction

Faulty numeric comparison pattern:

```java
// Wrong illustration: can overflow when numbers are far apart.
Comparator<Integer> unsafe = (a, b) -> a - b;
```

Use `Integer.compare(a, b)`, `Comparator.naturalOrder()`, or `Comparator.comparingInt(...)` matching the actual data type. If nulls exist, wrap an appropriate comparator with `nullsFirst`/`nullsLast`; manual subtraction neither handles null nor avoids overflow risk.

## 13. thenComparing and priority rules with null keys

Priority in a multi-criteria comparator is **left-to-right**:

```java
// Illustrative snippet.
Comparator<Employee> cmp =
    Comparator.comparing(
        Employee::department,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    ).thenComparing(
        Employee::name,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    ).thenComparingInt(Employee::id);
```

This rule:

1. Sorts by department, null department last.
2. **Only when departments tie**, compares by name, null name last within that department group.
3. **Only when both keys tie**, compares by ID ascending.

In other words, a null name will not necessarily appear at the **end of the entire list** if department remains the highest-priority key. If the intent is "all records missing a name go at the very end regardless of department", you must promote the **is-name-missing** comparison to the first criterion, and sort other fields afterward.

**Do not use `thenComparing` to patch over null failures in the first criterion.** If the first comparator throws NPE before returning a result, subsequent criteria never get a chance to run. Ensure **every nullable criterion** has a suitable comparator at its own level.

### 13.1. Empty, null, and error ordering may need separation

When business rules require a specific order like:

```text
valid values -> blank strings -> null -> invalid records
```

`nullsLast` alone is insufficient. You must define a **meaningful classification** (such as data status), and then compare status and values within each group. This policy should be tested with boundary examples rather than relying on null placement as a trick.

## 14. Common mistakes

### Mistake 1 — using naturalOrder() directly on a list containing null

`Comparator.naturalOrder()` does not accept null. If business rules require retaining null, wrap with `Comparator.nullsFirst/Last`. If null is invalid data, validate and reject instead of trying to sort.

### Mistake 2 — using nullsLast at the object layer when only the key is null

`Comparator.nullsLast(Comparator.comparing(Person::name))` protects against a **null Person**, yet if Person is non-null and `name() == null`, the key comparator can still throw NPE. Put `nullsLast` on the **key comparator** for nullable keys.

### Mistake 3 — protecting only the key when the element itself may be null

`Comparator.comparing(Person::name, nullsLast(...))` does not handle a null Person object. If the list allows null Persons, an outer wrapper is also needed.

### Mistake 4 — calling reversed() on the outside and changing the null policy

`nullsLast(naturalOrder()).reversed()` puts null first. If you want non-null descending while keeping null last, use `nullsLast(reverseOrder())`.

### Mistake 5 — passing null as the inner comparator and thinking it means natural order

`nullsFirst(null)` treats **all non-null values as equal**; it does not sort them alphabetically. In TreeSet/TreeMap, this risks losing elements/keys treated as duplicates.

### Mistake 6 — silently filtering nulls when business logic needs error detection

`filter(Objects::nonNull)` discards elements. Use it only when dropping them is valid; if null violates the data contract, report an error.

### Mistake 7 — assuming blank strings are handled like null by nullsLast

`""`, `"  "`, and `null` are three distinct states. To collapse them into one state or order them by priority, define an explicit normalization policy.

### Mistake 8 — using comparingInt on a nullable Integer field

Unboxing `null` throws NPE. For nullable keys, use `comparing(extractor, nullsLast(Comparator.naturalOrder()))` and keep the boxed type.

### Mistake 9 — assuming comparator returning 0 means equals() must be true

Comparator returning 0 means "equal in ordering". In `TreeSet`/`TreeMap`, it also governs element/key uniqueness. Consider consistency with `equals`.

### Mistake 10 — writing a comparator with a - b

Prone to overflow, contract violation, and mis-sorting. Use `Integer.compare` or built-in comparators, plus a separate null policy.

### Mistake 11 — using List.of(null) and expecting the comparator to handle it

`List.of(...)` rejects null. A comparator cannot protect against errors occurring **before sorting**. Use data structures and validation suited to the actual requirements.

### Mistake 12 — sorting an unmodifiable list

`List.sort` requires the list to support positional updates during sorting. If the source is unmodifiable, create `new ArrayList<>(source)` and sort it, or use `stream().sorted(comparator).collect(...)`.

### Mistake 13 — expecting nullsLast to handle bugs inside the key extractor

The comparator wrapper handles null values supplied at the right layer. If `extractor` itself throws an exception, mis-accesses non-null objects, or performs side effects, `nullsLast` will not catch or fix those bugs.

### Mistake 14 — not testing transitivity and ties

A comparator with multiple asymmetric `if` branches or inconsistent null rules can violate the contract. Prefer standard factory methods and test with value triples, nulls, and equal keys.

### Mistake 15 — expecting stable sort to rescue missing business ordering

Stable sort only preserves relative order when the comparator returns 0. If a specific order is required for each record, add an appropriate `thenComparing` secondary criterion.

## 15. Null policy design checklist

Before implementing sorting:

1. Is null a valid state or a data error to reject?
2. Should missing-data items be **kept**, **omitted**, **placed first**, or **placed last**?
3. Does null appear at the **object level**, the **sort key level**, or both?
4. Is the non-null field comparator natural order, reverse order, case-insensitive, or locale-aware?
5. When switching from ascending to descending, should null **stay last** or reverse along with other values?
6. Is there a secondary criterion for tied keys to produce deterministic ordering?
7. Is the comparator used in `List.sort` or in `TreeSet`/`TreeMap`, where `compare()==0` affects uniqueness?
8. Are there empty/blank/sentinel values requiring separate rules?
9. Is there any risk of unboxing nullable keys or overflow from hand-written numeric comparators?
10. Have you tested empty input, all nulls, one null, multiple nulls, two equal keys, and reversal cases?
11. If sorting from a Stream, are you preserving or intentionally discarding encounter order?
12. Is this policy reflected clearly enough in the comparator name or API documentation for callers?

## 16. Self-check questions

**Q1.** How does `Comparator.nullsFirst(Comparator.naturalOrder())` process `[3, null, 1]`?

**Answer:** `[null, 1, 3]`. Null is treated as less than every non-null number.

**Q2.** How does `Comparator.nullsLast(Comparator.naturalOrder())` process the sequence above?

**Answer:** `[1, 3, null]`. Null is treated as greater than every non-null number.

**Q3.** What does comparing two nulls with `nullsLast(...)` return?

**Answer:** Returns `0`, meaning two null values are equal in order.

**Q4.** Does `Comparator.nullsFirst(null)` sort `"An"` before `"Zoe"` alphabetically?

**Answer:** No. All **non-null** values are treated as equal by that comparator (returning 0).

**Q5.** Is `Comparator.comparing(Person::name, nullsLast(...))` safe enough when the list contains a **null Person**?

**Answer:** No. It protects against a null name key, not a null Person object. An outer `Comparator.nullsFirst/Last(...)` layer is required.

**Q6.** To sort numbers descending while keeping null last, choose `nullsLast(reverseOrder())` or `nullsLast(naturalOrder()).reversed()`?

**Answer:** Choose `nullsLast(reverseOrder())`. The outer `reversed()` form reverses null placement too.

**Q7.** Why might a `TreeSet` keep only one non-null string when using `nullsFirst(null)`?

**Answer:** Because the comparator returns 0 for every pair of non-null strings, so TreeSet treats them as duplicate ordering keys.

**Q8.** An object has `Integer age == null`; should you use `comparingInt(Person::age)`?

**Answer:** No, if age is nullable. Auto-unboxing can throw NPE; use `comparing(Person::age, nullsLast(naturalOrder()))`.

**Q9.** Do `filter(Objects::nonNull)` and `nullsLast(...)` mean the same thing?

**Answer:** No. `filter` removes null elements from the result; `nullsLast` keeps them and puts them at the end.

**Q10.** Does `List.sort` preserve the relative order of two elements when the comparator returns 0?

**Answer:** Yes, `List.sort` is a stable sort. However, if a business order is needed for those two elements, use `thenComparing`.

**Q11.** If the source is `List.of("A", "B")`, can you sort directly with `list.sort(cmp)`?

**Answer:** `List.of` returns an unmodifiable list; sorting it throws `UnsupportedOperationException`. Create `new ArrayList<>(list)` first if you need to reorder it.

**Q12.** Should the null policy live in the comparator or in validation?

**Answer:** It depends on requirements. If null is valid and needs a display position, use the comparator. If null violates input data rules, use validation; a comparator does not replace data validity rules.

## 17. Current Java documentation references

- [Oracle Java SE 25 — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): `compare` contract, `nullsFirst`, `nullsLast`, `naturalOrder`, `reverseOrder`, `comparing`, `thenComparing`, and `reversed`.
- [Oracle Java SE 25 — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List.sort`, sort stability, and list mutation operations.
- [Oracle Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `sorted(Comparator)`, lazy pipelines, and ordering guarantees for ordered streams.
- [Oracle Java SE 25 — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html): ordering-based uniqueness semantics and consistency requirements with `equals`.
- [Oracle Java SE 25 — TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html): comparators and support for null keys when permitted by the comparator.

**Takeaway:** `nullsFirst`/`nullsLast` explicitly specifies **null placement** in the ordering, while the inner comparator governs **non-null order**. Place the wrapper at the right layer (object or key), be careful with `reversed()`, never confuse `nullsFirst(null)` with natural order, and always choose a null policy based on business rules before sorting.