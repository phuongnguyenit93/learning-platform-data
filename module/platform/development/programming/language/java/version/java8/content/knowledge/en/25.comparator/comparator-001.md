# Comparator.comparing and Sort Key Extraction in Java

> **Scope:** Java 8 — Comparator. The focus is on turning an object sorting rule into **key extraction** followed by **key comparison**, using `Comparator.comparing` overloads and combinator methods. These Java 8 APIs explained here remain active in current JDKs; runnable examples maintain Java 8 compatibility.

## 1. The problem: sorting objects by a property

Suppose an application has a list of employees:

~~~java
final class Employee {
    private final int id;
    private final String name;
    private final int age;

    Employee(int id, String name, int age) {
        this.id = id;
        this.name = name;
        this.age = age;
    }

    int getId() { return id; }
    String getName() { return name; }
    int getAge() { return age; }
}
~~~

This is an **illustrative class**; Section 11 provides a standalone runnable Java program.

Employees do not have a single "correct" order. Depending on business requirements, we may want to:

- Sort by **name** ascending.
- Sort by **age** ascending.
- Sort by **department** ascending, then **salary** descending.
- Sort by name **case-insensitively**, using ID as a tie-breaker.
- Sort by a computed key, such as a normalized name or name length.

One manual way to write this for age is:

~~~java
Comparator<Employee> byAge = (left, right) ->
        Integer.compare(left.getAge(), right.getAge());
~~~

However, Java 8 allows expressing the intent directly:

~~~java
Comparator<Employee> byAge =
        Comparator.comparingInt(Employee::getAge);
~~~

The second form states clearly: **extract age from each Employee, then compare as primitive integers**. It is usually easier to read, safe against integer subtraction overflow bugs, and avoids the boxing of comparing via `Integer`.

For name:

~~~java
Comparator<Employee> byName =
        Comparator.comparing(Employee::getName);
~~~

These are two **illustrative snippets** requiring `import java.util.Comparator`. `Employee::getName` does not compare two Employees directly; it is a **key extractor** that extracts a `String` from each Employee. `Comparator.comparing` then uses the natural ordering of `String` for comparison.

## 2. How do Comparator, Comparable, and key extractors differ?

### 2.1. Comparator<T>: comparing two objects of type T

`Comparator<T>` is a functional interface whose core abstract method is:

~~~java
int compare(T left, T right);
~~~

Sign convention:

| Value of `compare(a, b)` | Meaning |
| --- | --- |
| Negative | `a` comes before `b` according to the sorting rule |
| `0` | `a` and `b` are equivalent **according to the comparator** |
| Positive | `a` comes after `b` according to the sorting rule |

A comparator is not required to return exactly `-1` or `1`; only the **sign** of the result matters. The comparator must guarantee sign antisymmetry, transitivity, and consistency of the "compares equal to 0" relation with respect to any third element.

### 2.2. Comparable<U>: keys that know how to compare themselves

Many types such as `String`, `Integer`, `Long`, `LocalDate`, and `BigDecimal` implement `Comparable` and therefore have a **natural ordering**.

- `String` has a natural lexicographical ordering based on Unicode/UTF-16 code units; it is **not automatically** Vietnamese name collation rules.
- `Integer`/`Long` compare by numerical value.
- `LocalDate` compares chronologically by date.
- `BigDecimal.compareTo` compares by numerical value, whereas `BigDecimal.equals` also considers scale; this matters when using a comparator in a sorted Set/Map.

`Comparator.comparing(keyExtractor)` uses the natural ordering of the key. It **does not require Employee to implement Comparable** if the extracted key is already Comparable.

### 2.3. Function<T,U>: extracting a key from an object

Key extraction is a mapping:

~~~text
Employee  -- getName -->  String
Employee  -- getAge  -->  int
Order     -- getDate -->  LocalDate
Product   -- getCode -->  String
~~~

For the `Comparator.comparing` form taking a `Function`, the key type `U` must satisfy `Comparable`, or the caller must provide a dedicated comparator for `U`.

For `comparingInt`, `comparingLong`, and `comparingDouble`, Java accepts specialized functional interfaces:

- `ToIntFunction<T>`: `int applyAsInt(T value)`.
- `ToLongFunction<T>`: `long applyAsLong(T value)`.
- `ToDoubleFunction<T>`: `double applyAsDouble(T value)`.

Key distinction: **a key extractor is not a comparator**. An extractor takes *one* object and returns a key; a comparator takes *two* objects and returns a comparison result.

## 3. Comparator.comparing(Function): keys with a natural order

Simplified Java 8 signature:

~~~java
static <T, U extends Comparable<? super U>>
Comparator<T> comparing(
        Function<? super T, ? extends U> keyExtractor);
~~~

Where:

- `T` is the type of elements to sort (for example, `Employee`).
- `U` is the extracted key type (for example, `String` or `LocalDate`).
- `Function<? super T, ? extends U>` can be a getter, a lambda, or a compatible transformation function.
- The bound `U extends Comparable<? super U>` requires the key to have a compatible **natural ordering**.
- The result is a `Comparator<T>`, **not** a `Comparator<U>`.

Examples:

~~~java
Comparator<Employee> byName =
        Comparator.comparing(Employee::getName);

Comparator<Employee> byNameLength =
        Comparator.comparing(e -> e.getName().length());

Comparator<Employee> byNormalizedName =
        Comparator.comparing(e -> e.getName().trim().toLowerCase(Locale.ROOT));
~~~

These are **illustrative snippets**, requiring `java.util.Comparator` and `java.util.Locale`, under the assumption that `getName()` returns a non-null string. The `byNameLength` form returns `Integer` via autoboxing from `int`, whereas if the target is strictly a primitive integer, the `comparingInt(e -> e.getName().length())` version generally expresses intent better.

**Note on `toLowerCase(Locale.ROOT)`:** this normalization approach is suitable if the application wants locale-independent string comparison rules, but it **does not replace natural language collation algorithms**. Sorting Vietnamese names according to regional rules may require `Collator`. In addition, case-insensitive string comparison may treat strings that differ under `equals` as equivalent; consider a tie-breaker if they need to be distinguished.

### 3.1. Method references and lambdas serve the same role

~~~java
Comparator<Employee> a =
        Comparator.comparing(Employee::getName);

Comparator<Employee> b =
        Comparator.comparing(e -> e.getName());
~~~

Both extract the same key from Employee. The method reference form is concise when a method with the right signature already exists; a lambda is useful if you need to transform or apply conditions before obtaining the key.

There is no need to create methods solely so every extractor can use `::`: the primary goal is **clear readability of the rule** and keeping the extraction function stable.

### 3.2. An extractor can compute a key

A key does not have to be a stored field:

~~~java
Comparator<String> byLength =
        Comparator.comparingInt(String::length);

Comparator<String> byFinalCharacter =
        Comparator.comparing(
                s -> s.substring(s.length() - 1));
~~~

This is **illustrative code**; `byFinalCharacter` is only valid on non-empty, non-null Strings. If the source can contain empty strings, the extractor must define how to handle them instead of letting `StringIndexOutOfBoundsException` occur unexpectedly.

**Important point:** `comparing` does not promise to "compute the key once and cache it". As the sorting algorithm compares many pairs, the getter or key calculation **may be invoked multiple times** for the same object. Therefore, the extractor should be fast, pure, side-effect-free, and return the same result throughout the sort.

## 4. Comparator.comparing(Function, Comparator): explicitly specifying key comparison

When the key has no natural order or business logic requires a custom order, use the two-parameter overload:

~~~java
static <T, U> Comparator<T> comparing(
        Function<? super T, ? extends U> keyExtractor,
        Comparator<? super U> keyComparator);
~~~

`keyExtractor` extracts a value of type `U` from each `T`; `keyComparator` determines the ordering between two `U` values. Type `U` **does not need** to implement `Comparable` because a comparator is supplied.

### 4.1. Case-insensitive names

~~~java
Comparator<Employee> byNameIgnoreCase =
        Comparator.comparing(
                Employee::getName,
                String.CASE_INSENSITIVE_ORDER);
~~~

Two employees named `"an"` and `"An"` have keys considered equal under this comparator, even though `"an".equals("An")` is `false`. When only sorting a list, this is valid; when used in a `TreeSet`, it can unintentionally drop one element.

To get a deterministic order when case-insensitive keys are equal, add a secondary criterion:

~~~java
Comparator<Employee> byNameIgnoreCaseThenId =
        Comparator.comparing(
                Employee::getName,
                String.CASE_INSENSITIVE_ORDER)
        .thenComparingInt(Employee::getId);
~~~

When names compare equal to 0, ID determines the order. Use a secondary criterion that matches the **semantics of the data**, rather than adding ID arbitrarily if the primary requirement is to preserve insertion order for equal keys.

### 4.2. Keys that are non-Comparable objects

Suppose `DeliveryWindow` has a `getStartEpochSeconds()` method but does not implement Comparable itself. You can supply a dedicated comparator for this type:

~~~java
Comparator<DeliveryWindow> byWindowStart =
        Comparator.comparingLong(DeliveryWindow::getStartEpochSeconds);

Comparator<Shipment> byDeliveryWindow =
        Comparator.comparing(
                Shipment::getWindow,
                byWindowStart);
~~~

This is an **illustrative snippet**, assuming `DeliveryWindow` and `Shipment` classes exist in the application with the getters shown above. `comparing(Function, Comparator)` allows sorting `Shipment` by `DeliveryWindow` keys without forcing `DeliveryWindow` to become Comparable.

### 4.3. Language/locale-aware sorting

`String.compareTo` and `String.CASE_INSENSITIVE_ORDER` do not automatically model full language-specific name ordering rules. Consider `java.text.Collator`:

~~~java
Collator vi = Collator.getInstance(new Locale("vi", "VN"));
Comparator<Employee> byVietnameseName =
        Comparator.comparing(Employee::getName, vi);
~~~

This is an **illustrative snippet**, requiring additional imports `java.text.Collator` and `java.util.Locale`. `Collator` can be configured according to language rules and holds configuration state; do not mutate the configuration of the same comparator mid-sort, and when using it across multiple threads, check the implementation's thread-safety guidance. Exact name ordering may depend on runtime locale/provider data; **do not assume exact stdout from this snippet**.

## 5. comparingInt, comparingLong, and comparingDouble

When the key is a primitive, prefer specialized overloads over boxing to wrappers:

| Factory | Extractor | Compared key |
| --- | --- | --- |
| `Comparator.comparingInt(...)` | `ToIntFunction<? super T>` | `int` |
| `Comparator.comparingLong(...)` | `ToLongFunction<? super T>` | `long` |
| `Comparator.comparingDouble(...)` | `ToDoubleFunction<? super T>` | `double` |

Examples:

~~~java
Comparator<Employee> byAge =
        Comparator.comparingInt(Employee::getAge);

Comparator<Employee> bySalary =
        Comparator.comparingLong(Employee::getSalary);

Comparator<Measurement> byReading =
        Comparator.comparingDouble(Measurement::getReading);
~~~

These are **illustrative snippets**; `Measurement` is a hypothetical class with a getter returning `double`. These overloads use the appropriate comparison operation for primitives; semantically they are equivalent to extracting the key and then comparing.

### 5.1. Avoiding overflow bugs when subtracting two values

Do not implement an integer comparator like:

~~~java
// WRONG: subtraction can overflow and invert the order incorrectly.
Comparator<Employee> risky =
        (a, b) -> a.getAge() - b.getAge();
~~~

If numbers are very large/negative or another `int` field has boundary values, subtraction can overflow. Use:

~~~java
Comparator<Employee> safe =
        Comparator.comparingInt(Employee::getAge);

// Or with a manual lambda:
Comparator<Employee> safeManual =
        (a, b) -> Integer.compare(a.getAge(), b.getAge());
~~~

Not every integer age will be large enough to trigger a bug in practice, but building the habit of using `comparingInt`/`Integer.compare` keeps code correct for all valid `int` values.

### 5.2. Monetary amounts and floating-point numbers

For monetary values requiring exact arithmetic, `BigDecimal` or integer smallest currency units (such as `long` cents) are usually chosen, rather than `double` merely because `comparingDouble` exists.

`comparingDouble` uses floating-point ordering following `Double.compare` semantics, which has rules for `NaN` and distinguishes `-0.0` from `+0.0`. If the application wants to normalize the two zero values or apply custom NaN rules, it must define a **domain-appropriate key/comparison**, rather than assuming floating-point obeys every mathematical intuition.

## 6. thenComparing: multi-criteria sorting, intentional tie-breaking

### 6.1. Sort by name, then ID

~~~java
Comparator<Employee> byNameThenId =
        Comparator.comparing(Employee::getName)
                .thenComparingInt(Employee::getId);
~~~

Meaning:

1. Compare `name` of the two Employees.
2. **Only if** the two names compare equal to `0`, compare `id`.
3. Return the result from the first decisive criterion.

If two employees are both named `"An"` with IDs `2` and `3`, then ID `2` comes before ID `3`. For different names, ID does not alter the order already decided by name.

Common forms:

~~~java
// Comparable key:
Comparator<Employee> c1 =
        Comparator.comparing(Employee::getTeam)
                .thenComparing(Employee::getName);

// Second key needing a dedicated Comparator:
Comparator<Employee> c2 =
        Comparator.comparing(Employee::getTeam)
                .thenComparing(Employee::getName,
                        String.CASE_INSENSITIVE_ORDER);

// Primitive key:
Comparator<Employee> c3 =
        Comparator.comparingInt(Employee::getAge)
                .thenComparingLong(Employee::getSalary);
~~~

These are **illustrative snippets**, assuming Employee has `getTeam()`, `getName()`, `getAge()`, and `getSalary()`; the runnable program has corresponding getters.

### 6.2. Priority order when chaining

~~~text
comparing(team)
  .thenComparing(name)
  .thenComparingInt(id)

=> team ascending
=> if same team: name ascending
=> if same team + name: id ascending
~~~

`thenComparing` does not "re-sort the entire list a second time" as two independent passes. It builds **a single composite Comparator** that compares keys in priority order like lexicographical comparison.

### 6.3. Should you always add a tie-breaker?

- For a **List** where preserving encounter order for elements with equal primary keys is desired, a tie-breaker is not strictly necessary because `List.sort` and `Stream.sorted` on ordered streams guarantee stability (see Section 9).
- For **reports requiring a deterministic order across all IDs**, adding a secondary criterion is appropriate.
- For **TreeSet/TreeMap**, if a comparator returns `0` for two domain-distinct objects, those two objects/keys may be treated as one: design the comparator to match the intended equality relation (see Section 10).

Do not add a secondary key just "to be safe" if doing so breaks the application's grouping semantics or stability policy.

## 7. reversed(): reversing the primary criterion or the entire chain?

### 7.1. Reversing the entire composite comparator

~~~java
Comparator<Employee> byTeamThenAge =
        Comparator.comparing(Employee::getTeam)
                .thenComparingInt(Employee::getAge);

Comparator<Employee> reversedAll = byTeamThenAge.reversed();
~~~

`reversedAll` reverses the **entire ordering relation**: team descending and, within each team, age descending. This is **not** "only age descending".

### 7.2. Team ascending, salary descending

The right approach is to reverse the **secondary salary comparator**, and then chain it:

~~~java
Comparator<Employee> byTeamSalaryDesc =
        Comparator.comparing(Employee::getTeam)
                .thenComparing(
                        Comparator.comparingLong(Employee::getSalary)
                                .reversed())
                .thenComparingInt(Employee::getId);
~~~

Meaning: `team` ascending; within the same team, `salary` descending; when team and salary are equal, `id` ascending.

Unintended behavior:

~~~java
Comparator<Employee> notJustSalaryDesc =
        Comparator.comparing(Employee::getTeam)
                .thenComparingLong(Employee::getSalary)
                .reversed();
~~~

The last snippet reverses **both team and salary**. When writing a multi-criteria comparator, check whether `reversed()` is called **before or after** `thenComparing(...)`.

### 7.3. Primary key descending, secondary key ascending

~~~java
Comparator<Employee> bySalaryDescThenIdAsc =
        Comparator.comparingLong(Employee::getSalary)
                .reversed()
                .thenComparingInt(Employee::getId);
~~~

Here `reversed()` is called **before** adding `thenComparingInt`, so salary is descending while ID remains ascending. This differs from `Comparator.comparingLong(...).thenComparingInt(...).reversed()`.

## 8. Handling null at the right layer: null objects and null keys

### 8.1. Null **elements** in a list

If a List contains `null` `Employee` elements, an extractor like `Employee::getName` cannot be invoked on null. You can wrap the object comparator:

~~~java
Comparator<Employee> nullEmployeesLast =
        Comparator.nullsLast(
                Comparator.comparing(Employee::getName));
~~~

During comparison, `null` Employees are placed last; non-null objects are still compared by name. This is an **illustrative snippet**; Employee names are assumed non-null.

### 8.2. Non-null objects whose extracted **key** is null

If an Employee has a nickname field that can be null, wrap the **key's** comparator:

~~~java
Comparator<Employee> nullNicknamesLast =
        Comparator.comparing(
                Employee::getNickname,
                Comparator.nullsLast(Comparator.naturalOrder()));
~~~

This is an **illustrative snippet**, assuming Employee has `getNickname()` returning a nullable `String`. Wrap `Comparator.nullsLast` **inside** the `comparing` overload to handle null nickname values.

The two snippets differ in where null occurs:

| Input object | Extracted key | Handling |
| --- | --- | --- |
| `Employee` may be null | Getter cannot be called | `nullsFirst/Last` **wraps Comparator<Employee>** |
| `Employee` is non-null | `getNickname()` may return null | `nullsFirst/Last` used as **keyComparator** |
| Both object and key may be null | Both cases | Wrap **both keyComparator and Comparator<Employee>** |

Combined example:

~~~java
Comparator<Employee> byNullableNickname =
        Comparator.nullsLast(
                Comparator.comparing(
                        Employee::getNickname,
                        Comparator.nullsFirst(
                                Comparator.naturalOrder())));
~~~

This is an illustrative snippet: **null Employees** go last, while **null nicknames** go first among non-null Employees.

### 8.3. Null and reversed

~~~java
Comparator<Employee> descNameNullObjectLast =
        Comparator.nullsLast(
                Comparator.comparing(Employee::getName).reversed());
~~~

This sorts names descending while keeping **null Employees last**. If you write `Comparator.nullsLast(...).reversed()`, null will be moved to the **front** because the entire ordering relation has been reversed.

**Note:** `Comparator.comparing` overloads validate that the `keyExtractor`/`keyComparator` arguments passed at comparator creation time are non-null; passing null directly for a required parameter is an error. This is different from a valid extractor occasionally *returning* null when invoked.

## 9. Sorting lists: List.sort, Collections.sort, and Stream.sorted

### 9.1. List.sort(Comparator)

~~~java
List<Employee> employees = new ArrayList<>(source);
employees.sort(Comparator.comparing(Employee::getName));
~~~

This is an **illustrative snippet** where `source` is a collection of Employees with appropriate imports. `List.sort` mutates the order **in-place within the List**. The List must support element replacement or not throw `UnsupportedOperationException` per the implementation's contract.

This method is stable: when the comparator returns `0` for two elements, their **relative pre-sort order is preserved**. This is useful if you want to sort by one criterion while respecting input order within tied groups.

### 9.2. Stream.sorted(Comparator)

~~~java
List<Employee> sorted = source.stream()
        .sorted(Comparator.comparingInt(Employee::getAge))
        .collect(Collectors.toList());
~~~

This is an illustrative snippet. `sorted` is an **intermediate operation**; the actual computation happens when the terminal `collect` runs. `source` is not sorted in place.

For an **ordered** Stream, `sorted` is stable: elements with comparator equality `0` preserve their relative encounter order. For an **unordered** Stream, `sorted` **does not guarantee stability**, though elements comparing non-zero are still ordered according to the comparator.

### 9.3. Collections.sort and Arrays.sort

The APIs `Collections.sort(list, comparator)` and `Arrays.sort(array, comparator)` continue to be supported and valid. In modern code using `List`, `list.sort(comparator)` is typically concise; choose the API according to the actual data structure rather than treating pre-Java 8 APIs as "deprecated".

### 9.4. Parallel mode does not alter the comparison contract

~~~java
List<Employee> result = source.parallelStream()
        .sorted(Comparator.comparingInt(Employee::getAge))
        .collect(Collectors.toList());
~~~

This is an **illustrative snippet**. For an ordered source, `sorted` must still yield results satisfying the comparator and stability; parallel execution does not permit a comparator to violate consistency.

However, sorting is a stateful operation that typically requires buffering data. Parallel streams incur overhead, memory consumption, and merging costs; they are **not automatically faster** than sequential sorting. Measure performance with realistic data/workloads before choosing it.

## 10. TreeSet/TreeMap: compare == 0 determines uniqueness

### 10.1. Comparators for List vs. comparators for element identity in SortedSet

With `List.sort`, two elements `a` and `b` with `compare(a,b)==0` can **coexist** in the list. Sorting only specifies their order.

With `TreeSet` or `TreeMap`, the comparator is also the mechanism that determines **equivalent keys/elements in the sorted structure**. If `compare(a,b)==0`, the two elements are treated as the same sort position or the two keys are treated as the same key. Adding the second element to a TreeSet does not create a new entry.

Example:

~~~java
Comparator<Employee> byTeam =
        Comparator.comparing(Employee::getTeam);

Set<Employee> byTeamOnly = new TreeSet<>(byTeam);
byTeamOnly.add(new Employee(1, "An", "Sales", 23, 10_000L));
byTeamOnly.add(new Employee(2, "Binh", "Sales", 25, 20_000L));

// byTeamOnly.size() == 1.
~~~

This is **illustrative code** based on the Employee constructor in Section 11 (parameters: id, name, team, age, salary). Both share the key `"Sales"`, so the comparator returns 0. This can be useful if business logic genuinely wants **one entry per team**, but it is easily a bug if the intention was to store **every employee**.

### 10.2. Comparator and equals must be consistent to satisfy the Set/Map contract

The general `Set`/`Map` contract is defined in terms of `equals`, whereas SortedSet/SortedMap rely on the ordering produced by the comparator. Therefore, for `TreeSet`/`TreeMap` to obey the general Set/Map contract, the relation:

~~~text
compare(a,b) == 0  <=>  a.equals(b) == true
~~~

should hold across all supported values.

If `Employee` equality is based on ID, a comparator by ID is the natural choice for a TreeSet that identifies the same employee by ID:

~~~java
Comparator<Employee> byId =
        Comparator.comparingInt(Employee::getId);
~~~

This is an illustrative snippet. It is **strictly consistent only** when `Employee.equals` actually defines equality by ID. If `Employee` still uses the default reference identity from `Object`, two distinct object instances with the same ID may compare equal to 0 while `equals` returns false.

**Do not mechanically append ID to every comparator** to "fix" every TreeSet; first determine the valid equality relation for the elements/keys.

### 10.3. Case-insensitive String example

~~~java
Set<String> names = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
names.add("An");
names.add("an"); // Does not create a second entry.
~~~

`"An".equals("an")` is `false`, yet the comparator treats these two strings as equal. Consequently, the TreeSet structure may not reflect the default Set equality relation. When using locale-based, accent-stripping, or case-insensitive comparators, note the impact on uniqueness.

## 11. Runnable program: comparing, key extractors, and tie-breakers

Save as **ComparatorComparingDemo.java**. The program uses only Java 8 syntax and APIs, and ensures printed results **do not depend on HashSet/HashMap ordering or JVM details**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class ComparatorComparingDemo {

    static final class Employee {
        private final int id;
        private final String name;
        private final String team;
        private final int age;
        private final long salary;

        Employee(int id, String name, String team, int age, long salary) {
            this.id = id;
            this.name = name;
            this.team = team;
            this.age = age;
            this.salary = salary;
        }

        int getId() { return id; }
        String getName() { return name; }
        String getTeam() { return team; }
        int getAge() { return age; }
        long getSalary() { return salary; }

        @Override
        public boolean equals(Object other) {
            return this == other
                    || (other instanceof Employee
                        && id == ((Employee) other).id);
        }

        @Override
        public int hashCode() {
            return Integer.hashCode(id);
        }

        @Override
        public String toString() {
            return id + ":" + name;
        }
    }

    public static void main(String[] args) {
        List<Employee> employees = Arrays.asList(
                new Employee(5, "Mai", "Sales", 29, 19_000_000L),
                new Employee(2, "An", "Tech", 31, 23_000_000L),
                new Employee(1, "Binh", "Tech", 27, 21_000_000L),
                new Employee(3, "An", "Sales", 25, 18_000_000L),
                new Employee(4, "Lan", "Sales", 29, 15_000_000L)
        );

        Comparator<Employee> byNameThenId =
                Comparator.comparing(Employee::getName)
                        .thenComparingInt(Employee::getId);

        Comparator<Employee> byAgeOnly =
                Comparator.comparingInt(Employee::getAge);

        Comparator<Employee> byAgeThenId =
                Comparator.comparingInt(Employee::getAge)
                        .thenComparingInt(Employee::getId);

        Comparator<Employee> byTeamSalaryDesc =
                Comparator.comparing(Employee::getTeam)
                        .thenComparing(
                                Comparator.comparingLong(
                                        Employee::getSalary).reversed())
                        .thenComparingInt(Employee::getId);

        System.out.println("source = " + employees);
        System.out.println("by name + id = "
                + employees.stream().sorted(byNameThenId)
                        .collect(Collectors.toList()));
        System.out.println("by age stable = "
                + employees.stream().sorted(byAgeOnly)
                        .collect(Collectors.toList()));
        System.out.println("by age + id = "
                + employees.stream().sorted(byAgeThenId)
                        .collect(Collectors.toList()));
        System.out.println("by team/salary desc = "
                + employees.stream().sorted(byTeamSalaryDesc)
                        .collect(Collectors.toList()));
        System.out.println("reversed name + id = "
                + employees.stream().sorted(byNameThenId.reversed())
                        .collect(Collectors.toList()));

        List<String> nullableNames =
                new ArrayList<>(Arrays.asList(
                        null, "bob", "Alice", "ann"));
        nullableNames.sort(
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER));
        System.out.println("names null last = " + nullableNames);

        Set<Employee> uniqueTeams = new TreeSet<>(
                Comparator.comparing(Employee::getTeam));
        uniqueTeams.addAll(employees);
        System.out.println("TreeSet by team size = "
                + uniqueTeams.size());

        // Employee.equals() in this demo also defines ID as identity.
        Set<Employee> uniqueIds = new TreeSet<>(
                Comparator.comparingInt(Employee::getId));
        uniqueIds.addAll(employees);
        System.out.println("TreeSet by id size = " + uniqueIds.size());
    }
}
~~~

Compile with JDK 17+ using Java 8-compatible API and syntax:

~~~bash
javac --release 8 ComparatorComparingDemo.java
java ComparatorComparingDemo
~~~

**Exact expected stdout:**

~~~text
source = [5:Mai, 2:An, 1:Binh, 3:An, 4:Lan]
by name + id = [2:An, 3:An, 1:Binh, 4:Lan, 5:Mai]
by age stable = [3:An, 1:Binh, 5:Mai, 4:Lan, 2:An]
by age + id = [3:An, 1:Binh, 4:Lan, 5:Mai, 2:An]
by team/salary desc = [5:Mai, 3:An, 4:Lan, 2:An, 1:Binh]
reversed name + id = [5:Mai, 4:Lan, 1:Binh, 3:An, 2:An]
names null last = [Alice, ann, bob, null]
TreeSet by team size = 2
TreeSet by id size = 5
~~~

### 11.1. Line-by-line explanation

1. `source` retains its input order because the program does not modify the original List.
2. `byNameThenId` compares names in natural order, then IDs ascending when names match. The two `An` employees are ordered ID `2` then `3`.
3. `byAgeOnly` compares only age. The two employees aged `29` are ID `5` and `4`; `Stream.sorted` on an ordered List is **stable**, so ID `5` remains before ID `4` as in the source.
4. `byAgeThenId` breaks the tie at age `29` using ascending ID, moving ID `4` ahead of ID `5`.
5. `byTeamSalaryDesc` places `Sales` before `Tech` under String natural order. Within `Sales`, salaries 19M, 18M, 15M descend; `Tech` has 23M before 21M.
6. `byNameThenId.reversed()` reverses **both keys**; within the `An` name group, ID `3` precedes ID `2`.
7. `nullsLast(String.CASE_INSENSITIVE_ORDER)` sorts text case-insensitively and places null at the end of the list.
8. `TreeSet` by team alone has **two** key values `Sales`/`Tech`, so it retains only two employees even though five were inserted.
9. `TreeSet` by ID keeps all five because IDs are distinct; in this example, `Employee.equals` is also based on ID, so the ID comparator's zero-equivalence relation is consistent with equality.

Every result is determined by the data and comparators; the program does not depend on locale, time, network queries, or HashMap iteration order.

## 12. Common mistakes when extracting sort keys

### Mistake 1 — Confusing comparing with an object Comparator

~~~java
Comparator<Employee> byName =
        Comparator.comparing(Employee::getName);
~~~

`Employee::getName` **returns a key**, not a function comparing two Employees. If you already have a custom `Comparator<String>`, use the two-parameter overload `comparing(Employee::getName, stringComparator)`.

### Mistake 2 — Using the one-parameter overload for a non-Comparable key

A custom `Money` or `Address` key type does not necessarily have a natural ordering. `comparing(Employee::getAddress)` may **fail to compile** if the Address key does not implement `Comparable`. Provide a keyComparator or extract a suitable Comparable key; do not use unsafe casts.

### Mistake 3 — Writing comparators with subtraction

~~~java
// Avoid: overflows on boundary integers.
(a, b) -> a.getId() - b.getId()
~~~

Use `Comparator.comparingInt(Employee::getId)` or `Integer.compare(...)`.

### Mistake 4 — Assuming reversed() only reverses the immediately preceding field

`comparing(team).thenComparingInt(age).reversed()` reverses the **entire chain**. If you only want age descending within ascending team, build a reversed age comparator inside `thenComparing`.

### Mistake 5 — Confusing null objects with null keys

`Comparator.nullsLast(Comparator.comparing(Employee::getName))` handles null **Employees**, not `getName()==null`. If the key can be null, wrap the **keyComparator**; if both can be null, wrap both layers.

### Mistake 6 — Expecting TreeSet to keep all elements even when comparator returns 0

`TreeSet` treats `compare(a,b)==0` as equivalent. A comparator comparing only by name or team can drop distinct elements/keys. Design tie-breakers consistent with `equals` and the Set's intent.

### Mistake 7 — Putting side-effecting calculations in the extractor

~~~java
// DESIGN BUG: key value can change on every comparison.
Comparator<Employee> unstable =
        Comparator.comparingLong(e -> System.nanoTime());
~~~

This is a **counter-example snippet**; it can violate the comparator contract and produce erratic sorting. Keys should be stable, and getters should not mutate objects, make network calls, or depend on the current time.

### Mistake 8 — Mutating sort fields during sorting

If an employee's name or age changes while `sort` is comparing elements, the same object can be ranked by different keys over time; the ordering relation may lose consistency. Sort over snapshots or immutable data when computing, especially under concurrency.

### Mistake 9 — Expecting the extractor to run exactly once

`Comparator.comparing` does not promise to cache keys; comparing multiple pairs can invoke getters multiple times. If key computation is expensive, consider **precomputing keys** and sorting records paired with their prepared keys.

### Mistake 10 — Using a locale comparator on data with nulls without handling null

`Collator` or `String.CASE_INSENSITIVE_ORDER` do not automatically handle all nulls. Wrap `nullsFirst/Last` at the proper layer and align with the input's null policy.

### Mistake 11 — Assuming equals and compare == 0 are the same

A comparator can treat two objects as equal even when `equals` is false. In a List, they coexist; in a TreeSet/TreeMap, one entry may replace or shadow the other. When creating keys for SortedMap/SortedSet, verify this relationship explicitly.

### Mistake 12 — Violating transitivity or antisymmetry

If a comparator uses different fields depending on the pair compared, or changes rules due to external state, you can end up with `compare(a,b)<0`, `compare(b,c)<0`, yet `compare(a,c)>0`. That is an invalid comparator. Some sort implementations may throw `IllegalArgumentException` when detecting a contract violation, but **never rely on it always throwing**; corrupted data or ordering can occur silently.

### Mistake 13 — Using sorting to imply deduplication rules

`List.sort` only changes order; it **does not remove duplicates**. `Stream.distinct` relies on `equals`, not on the `Comparator.comparing` just passed to `sorted`. If you want to group by key, consider `Collectors.groupingBy`; if you want uniqueness by comparator, carefully check the `TreeSet` contract and data-loss risks.

### Mistake 14 — Using lexical String order to represent a different domain rule

For example, codes `"A2"` and `"A10"` compared by natural String order may not match the expected numeric order. You need an extractor that extracts valid **numeric components** or an appropriate comparator; do not try to patch it with a few incomplete `replace` calls. For human names, use locale rules when needed rather than treating String natural order as universally correct linguistic sorting.

## 13. Measured optimization: key extraction cost

Suppose you are sorting 100,000 records using a CPU-intensive name normalization function. The form:

~~~java
employees.sort(Comparator.comparing(
        e -> expensiveNormalize(e.getName())));
~~~

is an **illustrative snippet**: `employees` is a mutable List and `expensiveNormalize` is a hypothetical pure function. The getter/normalization function may run **multiple times per object** because sorting compares many pairs. This problem is a good fit for *decorate–sort–undecorate*:

1. Traverse the data once and create `(sortKey, originalObject)` pairs; if stability across unordered sources is needed, record the input index as well.
2. Sort **the pairs by sortKey** with an appropriate Comparator and tie-breaker if needed.
3. Extract the `originalObject` back in the newly sorted order.

Conceptual example using JDK 8 classes:

~~~java
List<Map.Entry<String, Employee>> decorated = employees.stream()
        .map(e -> new AbstractMap.SimpleImmutableEntry<>(
                expensiveNormalize(e.getName()), e))
        .collect(Collectors.toList());

decorated.sort(Map.Entry.comparingByKey());

List<Employee> sorted = decorated.stream()
        .map(Map.Entry::getValue)
        .collect(Collectors.toList());
~~~

This is an **illustrative snippet**, requiring imports for `Map`, `AbstractMap`, `List`, and `Collectors`; `expensiveNormalize` is an application-defined function. When the source is an ordered List, stable sorting preserves the relative order for equal sortKeys. This avoids recomputing the expensive key across comparison passes, at the cost of allocating extra pairs and memory.

**Not every key extraction needs precomputation.** For simple O(1) getters and small datasets, a direct comparator is easy to read and sufficient. Measure with a reliable benchmark (such as JMH) if performance matters; do not optimize before knowing the bottleneck.

## 14. Designing clear sorting rules in applications

### 14.1. Sorting lists for UI/reports

Identify the factors:

- **Primary key:** name, price, time, status, or priority level.
- **Ascending/descending direction** of each key.
- **Null handling**: first or last, or whether nulls are forbidden.
- **String normalization**: case sensitivity, Vietnamese diacritics, locale.
- **Tie-breaker**: preserve input order, by ID, or by timestamp.
- **Mutation scope**: create a new List via Stream or sort in place.

Example prioritizing price descending, then code ascending:

~~~java
Comparator<Product> displayOrder =
        Comparator.comparingLong(Product::getPriceInCents)
                .reversed()
                .thenComparing(Product::getCode);
~~~

This is an **illustrative snippet** where `Product` is a hypothetical domain class representing prices in `long` cents to avoid `double` precision errors. If prices can exceed `long` range, choose an appropriate representation instead of defaulting to a primitive type.

### 14.2. Sorting large datasets and paginated APIs

If a paginated API sorts by timestamp but multiple records share the same timestamp, results across pages can be unpredictable without a tie-breaker. Usually you need to sort by `timestamp` and then a stable `id` per the domain contract.

~~~java
Comparator<Event> byTimeAndId =
        Comparator.comparing(Event::getTime)
                .thenComparingLong(Event::getId);
~~~

This is an **illustrative snippet** where `Event` has `getTime()` returning `Instant` or a suitable Comparable type. However, in-memory sorting **does not automatically solve** database pagination consistency when data mutates; ordering and snapshot/pagination policies must be defined at the right layer.

### 14.3. Do not mix "sorting" with "business key"

An object may have **multiple valid comparators** for different screens (by name, age, salary), yet only **one equals/hashCode strategy** based on logical identity if used as a value key. Do not change equality across the entire domain just to satisfy one sorting screen.

If you need uniqueness by name for a report, that is a key-grouping operation distinct from "employees with the same ID are the same person". Keep identity and presentation clearly separated.

## 15. Self-check exercises

**Q1.** Does `Comparator.comparing(Employee::getName)` require `Employee` to implement `Comparable`?

**Answer:** No. It uses the `String` returned by the getter as a Comparable key; `Employee` is only the element type being compared.

**Q2.** What is the difference between `Comparator.comparing(Employee::getAge)` and `Comparator.comparingInt(Employee::getAge)`?

**Answer:** The first uses `Function`, boxing the `int` value into `Integer` as a Comparable key; `comparingInt` uses `ToIntFunction`, avoiding unnecessary boxing and directly expressing integer comparison.

**Q3.** If the key does not implement Comparable, which overload should you use?

**Answer:** `Comparator.comparing(extractor, keyComparator)` with an appropriate comparator for the key type, or transform it into a valid Comparable key.

**Q4.** What is the priority order of `comparing(team).thenComparing(name).thenComparingInt(id)`?

**Answer:** Team first; only when teams are equal, compare name; and only when both team and name are equal, compare id.

**Q5.** What is the difference between `comparingInt(age).reversed().thenComparingInt(id)` and `comparingInt(age).thenComparingInt(id).reversed()`?

**Answer:** First expression: age descending, ID ascending on ties. Second expression: **both age and ID descending**.

**Q6.** Does `Comparator.nullsLast(Comparator.comparing(Employee::getName))` handle `getName()==null`?

**Answer:** No, it handles null Employee elements. To handle a null name key, use `comparing(Employee::getName, Comparator.nullsLast(Comparator.naturalOrder()))`.

**Q7.** Why might a `TreeSet` with a comparator by team only retain fewer elements than the input?

**Answer:** Because `TreeSet` treats two elements with `compare(a,b)==0` as equivalent. Two different Employees on the same team will not be added as a second entry.

**Q8.** Why should you avoid `(a,b) -> a.getId() - b.getId()`?

**Answer:** Subtraction on `int` can overflow and violate ordering; `Comparator.comparingInt(Employee::getId)` or `Integer.compare` compares safely.

**Q9.** On an ordered stream, does `sorted(comparingInt(age))` preserve the relative order of two employees with the same age?

**Answer:** Yes, because `Stream.sorted` on an ordered stream is stable. However, if `thenComparingInt(id)` is added, the order may change when IDs differ.

**Q10.** Is a key-extracting getter guaranteed to run only once per element?

**Answer:** No. Sorting can compare the same element many times, and `comparing` does not promise to cache extractor results. If keys are expensive, consider precomputing key–object pairs.

**Q11.** Does sorting a List with a case-insensitive comparator automatically remove one of `"An"`/`"an"`?

**Answer:** No, sorting a List only reorders elements. However, a TreeSet with that comparator treats them as equivalent and retains only one.

**Q12.** Does `String.compareTo` guarantee natural Vietnamese name ordering?

**Answer:** No. `String.compareTo` relies on String's natural lexicographic order and does not guarantee Vietnamese collation rules; when proper linguistic ordering is required, consider `Collator` with suitable locale data.

## 16. Summary

- **`Comparator.comparing(extractor)`** creates a comparator by extracting a `Comparable` key from each object.
- **`Comparator.comparing(extractor, keyComparator)`** uses a dedicated comparator when the key lacks a natural order or has custom business rules.
- **`comparingInt/Long/Double`** are overloads for primitive keys; they avoid boxing and avoid subtraction-based comparison bugs.
- **`thenComparing`** builds multi-criteria comparators; subsequent criteria are used only when preceding criteria compare equal to `0`.
- **`reversed`** reverses the entire current comparator at the point of call; calling it before or after `thenComparing` changes the meaning.
- **`nullsFirst/nullsLast`** must be placed at the right layer: null objects vs. null **keys**.
- **Sorting a List does not deduplicate**; `TreeSet/TreeMap` use `compare == 0` as equivalence, so consistency with `equals` must be considered.
- **Extractors should be pure, stable, and side-effect-free**. Do not assume keys are computed once per element; only precompute keys when performance data justifies it.
- The core APIs `comparing`, `thenComparing`, `comparingInt/Long/Double`, `reversed`, and `nullsFirst/Last` were introduced in **Java 8** and remain standard in current Java.

### Official references

- [Oracle Java SE 8 — Comparator: comparing, comparingInt, and thenComparing](https://docs.oracle.com/javase/8/docs/api/java/util/Comparator.html)
- [Oracle Java SE 26 — Comparator (current API including methods since Java 8)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
- [Oracle Java SE 8 — List.sort and stability](https://docs.oracle.com/javase/8/docs/api/java/util/List.html)
- [Oracle Java SE 26 — Stream.sorted](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — TreeSet: ordering consistent with equals](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html)
- [Oracle Java SE 26 — Collator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Collator.html)
