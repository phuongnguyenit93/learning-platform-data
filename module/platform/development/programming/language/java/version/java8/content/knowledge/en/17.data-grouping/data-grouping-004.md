# Mapping before collecting into groups with Java Stream (Java 8+)

## 1. Problem and goal

When grouping data with **Collectors.groupingBy(...)**, source data is not always already in the right shape to put into groups. Before collecting, we may need to normalize codes, transform objects into a new value, or keep only required fields.

There are two related approaches that **do not mean the same thing**:

1. **stream.map(mapper).collect(groupingBy(classifier, ...))**: transforms each element of the Stream **before** the grouping function receives it; the classifier operates on **the mapped value**.
2. **stream.collect(groupingBy(classifier, mapping(mapper, downstream)))**: the classifier groups **the input element**, while **Collectors.mapping** transforms elements passed to the collector of **each group**.

Both **Stream.map**, **Collectors.groupingBy**, and **Collectors.mapping** have existed since Java 8; they remain the APIs used in modern Java.

After this lesson, you can choose where to place mapping according to group-key semantics, determine the result `Map` type, avoid losing source information, combine `mapping` with `counting`/`toList`/`toSet`/`summingInt`, and properly handle duplicates, empty/missing data, ordering, and parallel streams.

### Scenario example

Input consists of employees with teams **Dev**, **DEV**, **dev**, **Ops**, and **ops**. By business rule, case variants of the same team name must be merged together.

If group keys are taken directly from the original strings, there will be **five keys**. If **trim() + toUpperCase(Locale.ROOT)** normalization is applied before grouping, only two keys remain:

~~~text
Dev, DEV, Ops, ops, dev
      |
      v
DEV, DEV, OPS, OPS, DEV
      |
      v
{DEV=3, OPS=2}
~~~

Placing mapping at the right position is the key to solving this problem.

## 2. How does the pipeline work?

Consider a sequence of steps:

~~~java
Map<String, Long> counts = employees.stream()
        .map(e -> normalize(e.department()))
        .collect(Collectors.groupingBy(
                Function.identity(),
                Collectors.counting()));
~~~

This illustrates the data flow, with **Employee** as the input type:

~~~text
Stream<Employee>
      |
      | map(Employee -> String)
      v
Stream<String>  -- normalized values
      |
      | collect(groupingBy(String -> String, counting()))
      v
Map<String, Long>
~~~

**map** is an *intermediate operation*: each element is converted to another value, possibly changing its type (**Stream<T> -> Stream<R>**). **collect** is a *terminal operation*: it triggers the pipeline and accumulates the result.

The phrase "mapping before collecting" refers to **logical order** in the pipeline, not that Java is forced to make one pass to materialize a whole mapped list and then a second pass to group. Streams normally process intermediate operations lazily during execution of the terminal operation.

If the mapper is a **one-to-one** mapping with no filtering step, the number of elements entering `collect` equals the number of source elements. However, multiple elements can produce **the same key** after normalization, reducing the number of groups. If **toSet()** is used afterward, the number of *distinct* values in each group can shrink further.

## 3. Approach 1 — Stream.map before Collectors.groupingBy

### 3.1. Normalize first, group by normalized value

~~~java
List<String> departments =
        Arrays.asList("Dev", "DEV", "Ops", "ops", "dev");

Map<String, Long> counts = departments.stream()
        .map(name -> name.trim().toUpperCase(Locale.ROOT))
        .collect(Collectors.groupingBy(
                Function.identity(),
                Collectors.counting()));

// Result contents: DEV=3, OPS=2.
// Map key iteration order is not guaranteed by default.
~~~

Analysis:

- **map** turns **"Dev"**, **"DEV"**, and **"dev"** into **"DEV"**.
- **Function.identity()** uses the normalized `String` itself as the group key.
- **counting()** counts elements belonging to each key and returns **Long**, so the result type is **Map<String, Long>**.
- Grouping is based on the post-mapping value, so variants of the same code are merged into one group.

To group by the **first letter** of the normalized name:

~~~java
Map<String, List<String>> byInitial = names.stream()
        .map(name -> name.trim().toUpperCase(Locale.ROOT))
        .collect(Collectors.groupingBy(
                name -> name.substring(0, 1)));
// name in the classifier is the transformed String.
~~~

In this short example, **names** is assumed to be a `List<String>` containing non-null strings that are non-empty after `trim`; otherwise, filter or validate before calling `substring(0, 1)`.

### 3.2. Mapping changes the type, so the classifier input type changes too

~~~java
List<Employee> employees = ...; // Existing Employee list.

Map<Integer, List<Integer>> salaryBuckets = employees.stream()
        .map(Employee::salary)
        .collect(Collectors.groupingBy(
                salary -> salary / 100));
~~~

This is an illustrative snippet assuming `Employee` has a **salary()** method, not a standalone program.

After **map(Employee::salary)**, the pipeline element type is **Integer**. The classifier **salary -> salary / 100** groups *salary values*, and no longer receives an `Employee`. The result is **Map<Integer, List<Integer>>**.

If right after **map(Employee::salary)** you write **groupingBy(Employee::department)**, the code **will not compile**, because the classifier expects an `Employee` while the current element is already an `Integer`. Once mapping keeps only salary, the original department information is no longer in the Stream element.

**Rule:** Only map the entire element before grouping when the group key **can be computed from the new value** or you intentionally retain enough information in an intermediate object.

### 3.3. Mapping the whole object before grouping

When multiple fields are needed after mapping, you can construct a normalized object and group by the new object:

~~~java
// Compact example, assuming Employee has a matching constructor.
Map<String, List<Employee>> normalized = employees.stream()
        .map(e -> new Employee(
                normalize(e.department()),
                normalize(e.name()),
                e.salary()))
        .collect(Collectors.groupingBy(Employee::department));
~~~

Trade-off to consider: a new `Employee` is allocated for every element, adding allocation cost. This is unnecessary if the goal is simply using a normalized key and extracting one field; in that case, **a normalizing classifier + downstream mapping** usually expresses the intent more cleanly.

## 4. Approach 2 — Mapping in the downstream collector of groupingBy

General form:

~~~java
Collectors.groupingBy(
        classifier,
        Collectors.mapping(mapper, downstreamCollector)
)
~~~

This is a *cascaded reduction*: first each element is **classified into a group by the classifier**, and then **mapper** transforms the value passed to that group's **downstreamCollector**.

Example: group employees by raw department, but keep only **uppercase names** in each group:

~~~java
Map<String, List<String>> namesByRawDepartment = employees.stream()
        .collect(Collectors.groupingBy(
                Employee::department,
                Collectors.mapping(
                        e -> normalize(e.name()),
                        Collectors.toList())));
~~~

Here:

- **classifier** sees **Employee**, so keys are the original **e.department()**.
- **mapper** inside **Collectors.mapping** also receives **Employee** and produces a normalized **String** name.
- **toList()** collects the strings into each key's list.
- The final `Map` type is **Map<String, List<String>>**, not **Map<String, List<Employee>>**.

**Important point:** **Collectors.mapping** only changes the values passed to the downstream collector; it **does not automatically normalize group keys**. If the classifier is **Employee::department**, then **"Dev"**, **"DEV"**, and **"dev"** remain distinct keys.

### 4.1. Need to normalize both keys and values?

Simply normalize in both the **classifier** and the **downstream mapping**:

~~~java
Map<String, List<String>> namesByDepartment = employees.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                Collectors.mapping(
                        e -> normalize(e.name()),
                        Collectors.toList())));
~~~

This time the classifier produces **DEV** or **OPS** keys; the downstream produces a list of normalized names. The `Employee` data remains available to both functions without constructing new objects.

### 4.2. Need only normalized keys while keeping full Employee objects?

If you want a `Map` grouped by normalized codes while keeping **full objects** in each `List`, **Collectors.mapping** is not needed:

~~~java
Map<String, List<Employee>> employeesByDepartment =
        employees.stream().collect(Collectors.groupingBy(
                e -> normalize(e.department())));
~~~

This is an important case: **not every grouping problem needs mapping**. Choose the simplest structure that satisfies the data contract.

## 5. Comparing mapping placement on the same dataset

Suppose five employees have departments as follows:

| Employee | Raw department | Normalized name |
| --- | --- | --- |
| An | Dev | AN |
| Binh | DEV | BINH |
| Chi | Ops | CHI |
| Dung | ops | DUNG |
| An | dev | AN |

| Pipeline | Group key based on | Value in group | Result type |
| --- | --- | --- | --- |
| map(normalized department) -> groupingBy(identity, counting) | Post-map `String` | Count | Map<String, Long> |
| groupingBy(Employee::department, mapping(name, toList)) | Original `Employee` | Mapped name | Map<String, List<String>> |
| groupingBy(normalized department, mapping(name, toList)) | Original `Employee` via normalizing classifier | Mapped name | Map<String, List<String>> |
| groupingBy(normalized department) | Original `Employee` via normalizing classifier | Original `Employee` | Map<String, List<Employee>> |
| map(normalized name) -> groupingBy(initial of name) | Post-map `String` | Mapped name | Map<String, List<String>> |

Choose **Stream.map before groupingBy** when the **unit of data being grouped** itself changes from `T` to `R` and the entire grouping stage only needs `R`. Choose **groupingBy(..., mapping(...))** when keys must be computed from `T` while the final per-group values only need a projected form `R`.

Both approaches can sometimes produce similar-looking data, yet they are **not mechanically interchangeable** because of differing classifier input types and retained information.

## 6. Runnable example: normalizing, grouping, counting, deduplicating, and aggregating

The following example uses only APIs available since Java 8, while compiling and running on current Java 17+. Create **MappingGroupingDemo.java**:

~~~java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class MappingGroupingDemo {
    static final class Employee {
        final String department;
        final String name;
        final int salary;

        Employee(String department, String name, int salary) {
            this.department = department;
            this.name = name;
            this.salary = salary;
        }

        String department() { return department; }
        String name() { return name; }
        int salary() { return salary; }
    }

    static String normalize(String value) {
        return value.trim().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        List<Employee> people = Arrays.asList(
                new Employee("Dev", " An ", 100),
                new Employee("DEV", "Binh", 150),
                new Employee("Ops", "Chi", 90),
                new Employee("ops", "Dung", 120),
                new Employee("dev", "An", 110));

        Map<String, Long> counts = people.stream()
                .map(e -> normalize(e.department()))
                .collect(Collectors.groupingBy(
                        Function.identity(),
                        LinkedHashMap::new,
                        Collectors.counting()));

        Map<String, List<String>> rawKeys = people.stream()
                .collect(Collectors.groupingBy(
                        Employee::department,
                        LinkedHashMap::new,
                        Collectors.mapping(
                                e -> normalize(e.name()),
                                Collectors.toList())));

        Map<String, List<String>> groupedNames = people.stream()
                .collect(Collectors.groupingBy(
                        e -> normalize(e.department()),
                        LinkedHashMap::new,
                        Collectors.mapping(
                                e -> normalize(e.name()),
                                Collectors.toList())));

        Map<String, Set<String>> distinctNames = people.stream()
                .collect(Collectors.groupingBy(
                        e -> normalize(e.department()),
                        LinkedHashMap::new,
                        Collectors.mapping(
                                e -> normalize(e.name()),
                                Collectors.toCollection(LinkedHashSet::new))));

        Map<String, Integer> salaries = people.stream()
                .collect(Collectors.groupingBy(
                        e -> normalize(e.department()),
                        LinkedHashMap::new,
                        Collectors.summingInt(Employee::salary)));

        Map<String, List<String>> initials = people.stream()
                .map(e -> normalize(e.name()))
                .collect(Collectors.groupingBy(
                        name -> name.substring(0, 1),
                        LinkedHashMap::new,
                        Collectors.toList()));

        System.out.println("counts: " + counts);
        System.out.println("raw keys: " + rawKeys);
        System.out.println("grouped names: " + groupedNames);
        System.out.println("distinct names: " + distinctNames);
        System.out.println("salaries: " + salaries);
        System.out.println("initials: " + initials);
    }
}
~~~

Run commands:

~~~bash
javac MappingGroupingDemo.java
java MappingGroupingDemo
~~~

Exact output:

~~~text
counts: {DEV=3, OPS=2}
raw keys: {Dev=[AN], DEV=[BINH], Ops=[CHI], ops=[DUNG], dev=[AN]}
grouped names: {DEV=[AN, BINH, AN], OPS=[CHI, DUNG]}
distinct names: {DEV=[AN, BINH], OPS=[CHI, DUNG]}
salaries: {DEV=360, OPS=210}
initials: {A=[AN, AN], B=[BINH], C=[CHI], D=[DUNG]}
~~~

Explanation of each output:

1. **counts** uses **Stream.map(...) before collect**: normalizes departments to **DEV/OPS**, then **groupingBy(identity, counting)**. Three people are in DEV, two in OPS.
2. **rawKeys** uses **downstream mapping** for names, while the classifier remains **Employee::department**. Hence keys **Dev**, **DEV**, **dev**, **Ops**, and **ops** do not merge.
3. **groupedNames** normalizes in both the classifier and downstream mapping, so both keys and names in the lists are consistent.
4. **distinctNames** is like `groupedNames`, but uses **toCollection(LinkedHashSet::new)** so the two **AN** values in DEV collapse to one. The `Set` preserves insertion order in this sequential run.
5. **salaries** aggregates by group: DEV = **100 + 150 + 110 = 360**, OPS = **90 + 120 = 210**. **summingInt** is preferable to building a salary list and summing manually.
6. **initials** demonstrates that after **map(Employee -> String)**, the classifier sees **normalized names**, so it groups by the first letter of the name; department information is no longer in the Stream element.

In this program, **LinkedHashMap::new** is explicitly provided so the sequential Stream's key print order is easy to verify: keys are first encountered in the order `DEV` then `OPS`. **LinkedHashSet::new** preserves the order of distinct values; this is intentional in the example, not an automatic behavior of default **groupingBy**.

## 7. Combining mapping with other downstream collectors

**Collectors.mapping(mapper, downstream)** is not limited to **toList()**. It accepts any collector compatible with the post-mapping data type.

| Goal | Suitable downstream | Result per group |
| --- | --- | --- |
| Keep transformed names, including duplicates | `mapping(nameMapper, toList())` | `List<String>` |
| Keep unique names, order unimportant | `mapping(nameMapper, toSet())` | `Set<String>` |
| Keep unique names and insertion order | `mapping(nameMapper, toCollection(LinkedHashSet::new))` | `Set<String>` with insertion order |
| Number of elements in group | `counting()` | `Long` |
| Sum of numeric values | `summingInt(Employee::salary)` | `Integer` |
| Summary min/max/avg/count | `summarizingInt(Employee::salary)` | `IntSummaryStatistics` |

The two cases **counting()** and **summingInt(...)** do not need an extra **mapping()** wrapper when the goal is simply counting or summing integers. **summingInt** accepts the `Employee`-to-`int` function directly. This avoids creating unnecessary intermediate objects.

If you want to store rounded scores or categorized labels before grouping, downstream `mapping` can combine with **toList** or **toSet** to collect labels, provided the mapper clearly expresses the business rule.

### 7.1. Duplicates: distinguishing count from distinct count

The normalized name data for DEV is **[AN, BINH, AN]**.

- **mapping(nameMapper, toList())** returns three items, keeping both occurrences of **AN**.
- **mapping(nameMapper, toSet())** returns two distinct values without guaranteeing `Set` iteration order.
- **mapping(nameMapper, toCollection(LinkedHashSet::new))** returns two distinct values in the insertion order of a sequential ordered Stream.
- **counting()** returns **3**, because it counts employees; it does not automatically count distinct names.

If the requirement is **count distinct names in each department**, do not use `counting()` directly on employees. You can collect a `Set` of normalized names per group and take the `Set`'s **size()**, or use a collector with a finisher tailored to the problem. Consider the memory cost of storing a `Set` per group if data is very large.

### 7.2. Separating key determination from value transformation

Suppose you want to merge departments by normalized code, while the final list must contain **names as in the original data**:

~~~java
Map<String, List<String>> originalNames = people.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                Collectors.mapping(
                        Employee::name,
                        Collectors.toList())));
~~~

The DEV result can contain **" An "**, **"Binh"**, **"An"** matching the source data. This is not a bug; the mapper is simply **Employee::name**, without calling `normalize`. This illustrates the principle: **the key-generating function and the value-transforming function are two independent decisions**.

## 8. Being careful with result ordering and Map type

**Collectors.groupingBy(classifier)** makes no guarantees about the concrete `Map` type, key iteration order, mutability, thread safety, or serializability of the returned `Map`/`List`. If you need a specific property, request it using **mapFactory** and an appropriate downstream collector.

### Want keys in alphabetical order

~~~java
Map<String, List<String>> alphabetical = people.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                TreeMap::new,
                Collectors.mapping(
                        e -> normalize(e.name()),
                        Collectors.toList())));
~~~

**TreeMap** sorts keys according to the natural order of `String`. Unlike **LinkedHashMap**, it does not preserve "whichever key is seen first prints first."

### Want to preserve key appearance order in a sequential stream

~~~java
Map<String, List<String>> insertionOrder = people.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                LinkedHashMap::new,
                Collectors.mapping(
                        e -> normalize(e.name()),
                        Collectors.toList())));
~~~

With **people.stream()** from an ordered `List` and sequential execution in this example, the first key encountered is `DEV`, followed by `OPS`; `LinkedHashMap` iterates in insertion order. If switching to a source without encounter order, do not assume deterministic group ordering.

Additional note: **a `Map` maps from one key to one group result**. Two keys that are **equals** fall into the same group. With `String`, **"Dev"** and **"DEV"** differ unless you actively normalize; if using custom objects as keys, implement stable, consistent **equals/hashCode** and avoid mutating key objects after inserting them into the `Map`.

## 9. Common mistakes: losing data, type mismatches, and null

### 9.1. Mapping too early and losing the grouping field

~~~java
// After map, only String remains. Cannot retrieve department from String.
employees.stream()
        .map(Employee::name)
        // .collect(Collectors.groupingBy(Employee::department)); // Does not compile
        .collect(Collectors.toList());
~~~

Fix by using **groupingBy(Employee::department, mapping(Employee::name, toList()))**, or mapping to a new object that retains both the key and value fields.

### 9.2. Confusing downstream mapping with key normalization

~~~java
// Keys remain raw department values, not automatically DEV/OPS.
Map<String, List<String>> incorrectForNormalizedKeys =
        employees.stream().collect(
                Collectors.groupingBy(
                        Employee::department,
                        Collectors.mapping(
                                e -> normalize(e.name()),
                                Collectors.toList())));
~~~

This code is completely valid technically; it only **fails the business requirement if normalized key grouping is needed**. The fix is to normalize the **classifier**.

### 9.3. Null data or empty strings

~~~java
// Preprocessing step when the source may contain records missing department:
List<Employee> valid = employees.stream()
        .filter(e -> e != null
                && e.department() != null
                && !e.department().trim().isEmpty())
        .collect(Collectors.toList());
~~~

This illustration applies to `Employee` having **department()** as in the example. **normalize** calls **trim()**, so it throws **NullPointerException** on null input. Standard `groupingBy` implementations on the JDK also do not permit the classifier to produce **null keys**; avoid relying on null keys.

If null carries valid meaning in the domain, define a clear rule: skip records with missing keys, use a substitute key such as **"UNKNOWN"**, or report an input validation error. Do not silently lump all invalid values into one group if that distorts business logic.

For systems handling Unicode, **String.strip()** (available since Java 11) handles Unicode whitespace better than **trim()** in several cases; choose normalization rules according to the data specification. Whether using `trim` or `strip`, if group codes involve letter case, pass **Locale.ROOT** to **toUpperCase(...)** to avoid results depending on the machine's default locale. Do not assume simple uppercasing solves every Unicode normalization problem.

### 9.4. Transformations with side effects

~~~java
// Do not write to a shared List as a side effect of map:
List<String> globalNames = new ArrayList<>();

List<String> result = employees.parallelStream()
        .map(e -> {
            String name = normalize(e.name());
            globalNames.add(name); // Wrong: shared mutable state / data race
            return name;
        })
        .collect(Collectors.toList());
~~~

The bug lies in **globalNames.add(name)**, not in transforming the `String`. Mappers used in Streams should be **non-interfering** (do not modify the source) and **stateless** (do not depend on mutable state). Return the value from the mapper and let the `Collector` manage accumulation.

### 9.5. Confusing groupingBy with toMap

**groupingBy** is designed for **multiple elements sharing a key** and collects values per group. **toMap(keyMapper, valueMapper)** without a merge function can throw **IllegalStateException** when two elements produce the same key. If the result needs multiple `Employee`s under one department, choose `groupingBy`; if a single value per key is needed, specify a conflict-merging rule when using `toMap`.

## 10. Where should filter go relative to mapping and grouping?

The position of **filter** determines what gets kept. When the filter condition requires normalized values, you can do **map -> filter -> groupingBy**, provided the map retains all information needed by the classifier.

~~~java
List<String> tags = Arrays.asList(" api ", "", "API", "web");

Map<String, Long> normalizedCounts = tags.stream()
        .map(tag -> tag.trim().toUpperCase(Locale.ROOT))
        .filter(tag -> !tag.isEmpty())
        .collect(Collectors.groupingBy(
                Function.identity(),
                Collectors.counting()));
// Contents: API=2, WEB=1.
~~~

If you need to filter by one `Employee` field **and** still group by another, **filter `Employee` first**, then use **groupingBy** and downstream **mapping**. Do not map to a `String` name and then try to read salary or department.

### Comparison with Collectors.filtering (Java 9+)

This knowledge applies in modern JDKs, though **Collectors.filtering** was added in Java 9, so the following example requires Java 9+:

~~~java
Map<String, List<String>> highPaidByDepartment =
        people.stream().collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                LinkedHashMap::new,
                Collectors.filtering(
                        e -> e.salary() >= 130,
                        Collectors.mapping(
                                e -> normalize(e.name()),
                                Collectors.toList()))));
~~~

With the demo data, the result is **{DEV=[BINH], OPS=[]}**. The `OPS` group still had input employees, but all were excluded by the **filtering** downstream, so its group list is empty.

If that condition is moved to **people.stream().filter(e -> e.salary() >= 130).collect(groupingBy(...))**, the `OPS` group **does not appear** because no qualifying elements reach the classifier.

This difference matters when reports must show a group with **0 results** that **still had input records**. You do not need downstream `filtering` if the requirement is only to return groups with matching elements.

## 11. Mapping vs. flatMapping

**map** transforms one element into **one result value**; if that value is a **List<String>**, each element of the new Stream is the entire `List` itself, without automatically flattening the `List`'s elements.

**flatMap** transforms one element into a Stream of sub-elements, then flattens those sub-streams into a single Stream. If an `Employee` has multiple tags, `flatMap` allows grouping individual tags when the unit to group is the tag, though it can lose `Employee` details if only tags are kept.

For downstream collectors, Java 9+ provides **Collectors.flatMapping(...)**, which lets you keep a classifier based on the original `Employee` and feed **multiple sub-values** into the group. This is a useful modern tool when the output needs all skills/tags/products attached to each element.

Choose:

- **map before groupingBy** when the element being grouped itself needs to change.
- **mapping downstream** when each element belonging to a group produces a single downstream value.
- **flatMap before groupingBy** when the unit to group is each flattened sub-element.
- **flatMapping downstream** when the group key depends on the parent element, while each parent element contributes multiple sub-values.

Do not use `flatMap` if the problem only needs **one value per Employee**; it makes types and element counts harder to track.

## 12. Parallel streams and performance

You can combine these operators with **parallelStream()**, provided mappers, classifiers, and downstream collectors follow their contracts.

- **map**, **mapping**, and **classifier** should be pure functions: same input produces same output, no writes to shared variables, and no modification of source data.
- Default **groupingBy(...)** is not a concurrent collector; during parallel execution, combining local maps can be costly.
- **groupingByConcurrent(...)** can help when preserving element order within each group is unnecessary; it is itself a **concurrent, unordered collector**. Do not choose it if per-group list order is a business requirement.
- Adding a **map** that constructs intermediate objects can create allocation pressure; when you only need a normalized classifier and a single extracted property, downstream `mapping` can reduce object allocations.
- **parallel()** is not automatically faster: efficiency depends on element count, normalization cost, key distribution, merge cost, and runtime environment. Benchmark with representative data before deciding.

The demo example uses a **sequential stream()** and `LinkedHashMap::new` so printed output has a readable order. If switching to parallel, do not make lambda invocation order or local map creation/merging order a business assumption.

## 13. Workflow for choosing a solution in a project

**Step 1 — Identify the group key.** Does the input need grouping by raw department, normalized department, name initial, or another attribute? Keys must be stable and have proper `equals`/`hashCode` rules.

**Step 2 — Identify elements kept in each group.** Do you need original `Employee`s, only names, a `Set` of distinct names, counts, total salary, or summary statistics? Answer clearly to choose the downstream collector.

**Step 3 — Identify permissible information loss.** If you map `Employee` to `String` name first, do you still need department or salary? If yes, keep `Employee` through the classifier or create an intermediate object with enough fields.

**Step 4 — Define normalization and missing-data handling.** Specify exact `trim`/`strip`, uppercasing, default codes, null/empty handling, and cases where distinct keys collapse into one key.

**Step 5 — Define ordering and deduplication requirements.** If key order is needed, use `TreeMap`/`LinkedHashMap` as appropriate. If distinct-value order is needed, use `toCollection(LinkedHashSet::new)` with an ordered source and sequential processing when that order matters.

**Step 6 — Verify with representative test data.** Include at least two keys colliding after normalization, multiple records in one group, duplicate names, single-element groups, empty input, and records with missing fields if possible. Compare results against business requirements, not just return types.

**Step 7 — Simplify.** If only per-group count, sum, or average is needed, use `counting`/`summingInt`/`averagingInt`. Do not create unnecessary lists or intermediate objects just to compute a number.

## 14. Practice and solutions

### Question 1 — Where is the group key created?

~~~java
Map<String, List<String>> result = employees.stream()
        .map(Employee::name)
        .collect(Collectors.groupingBy(
                name -> name.substring(0, 1)));
~~~

**Solution:** The classifier receives **String name**, not `Employee`. The key is the first character of the **unnormalized** name; upper/lowercase letters can become separate keys. To normalize first, insert **map(name -> normalize(name))** before `groupingBy`.

### Question 2 — Group by department, keeping only normalized names

**Solution:**

~~~java
Map<String, List<String>> result = employees.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                Collectors.mapping(
                        e -> normalize(e.name()),
                        Collectors.toList())));
~~~

Both classifier and mapping receive `Employee`. No new `Employee` object needs to be allocated, and department is not lost before grouping.

### Question 3 — Why does DEV have three names while the Set has only two?

**Solution:** The source data has two employees named `An`; after normalization both become **AN**. **toList** keeps all three values `[AN, BINH, AN]`, whereas **toSet** / **LinkedHashSet** keeps distinct values `[AN, BINH]`. This is deduplication behavior, not a record lost due to `map`.

### Question 4 — After mapping, why is the following snippet ill-typed?

~~~java
employees.stream()
        .map(Employee::salary)
        // .collect(Collectors.groupingBy(Employee::department));
        .collect(Collectors.toList());
~~~

**Solution:** The element type after `map` is `Integer`. A classifier calling an `Employee` method does not fit. To group salaries by department:

~~~java
Map<String, List<Integer>> result = employees.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                Collectors.mapping(
                        Employee::salary,
                        Collectors.toList())));
~~~

### Question 5 — Need to count employees per department; is mapping needed?

**Solution:** No. Use **groupingBy(classifier, counting())** directly:

~~~java
Map<String, Long> counts = employees.stream()
        .collect(Collectors.groupingBy(
                e -> normalize(e.department()),
                Collectors.counting()));
~~~

Only place **map** before `groupingBy` if the Stream itself is to be used in transformed form for subsequent steps.

## 15. Things to remember

1. **Stream.map(...) before collect** transforms elements across the entire pipeline; **groupingBy** receives the mapped values.
2. **Collectors.mapping(...) inside groupingBy** only transforms values passed to the downstream collector; **group keys are still determined by the classifier**.
3. If the classifier needs `Employee` information, do not map `Employee` to `String`/`Integer` and lose that information before grouping.
4. Normalize keys in the classifier when variants of the same code must merge; normalize values in the downstream mapper when a different format is needed inside groups.
5. **counting/summingInt/summarizingInt** operate directly on each group; **toList/toSet/LinkedHashSet** have distinct rules for duplicates and ordering.
6. Clarify nulls, empty strings, post-normalization key collisions, functions with side effects, and `Map` ordering. Use **mapFactory** when `Map` type/ordering must be deterministic.
7. Design pipelines around **key and value semantics**, not merely because two snippets both return a `Map`; test with data having equivalent keys written differently.

### Still-applicable official Java documentation

- **Stream.map** and non-interference/statelessness rules: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- **Collectors.groupingBy**, **Collectors.mapping**, **Collectors.counting**, **Collectors.summingInt**, **Collectors.filtering**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- **Stream package summary** on intermediate operations, parallelism, encounter order, and collection: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
