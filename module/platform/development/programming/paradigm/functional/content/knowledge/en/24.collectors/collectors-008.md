# `mapping`, `flatMapping`, `filtering`, and `collectingAndThen`

An HR report needs to group employees by **department**, retain departments that have employees even if nobody is currently active, and then extract a **deduplicated**, sorted, and unmodifiable **list of skills**. In the Java Stream API, this is not merely a `map` or `filter` problem: we need to **transform data during collection**, meaning one collector wraps another.

~~~java
Map<String, List<String>> skillsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.flatMapping(
                e -> e.skills().stream(),
                Collectors.mapping(
                    String::strip,
                    Collectors.collectingAndThen(
                        Collectors.toCollection(TreeSet::new),
                        List::copyOf
                    )
                )
            )
        )
    ));
~~~

This is an **orienting example**: it assumes `Employee` has accessors `department`, `active`, `skills`, non-null skills, and appropriate imports. A **complete program controlling normalization, empty keys, and map immutability** appears in the case study section.

Let's read the pipeline **layer by layer**:

~~~text
Employee
   |
   +-- groupingBy(Employee::department) ---> one group/department
          |
          +-- filtering(Employee::active) -> active employees only
                 |
                 +-- flatMapping(skills.stream)
                        -> 0/many skill Strings per employee
                       |
                       +-- mapping(String::strip)
                              -> clean each String
                             |
                             +-- toCollection(TreeSet::new)
                                    -> collect unique, sorted skills
                                   |
                                   +-- collectingAndThen(..., List::copyOf)
                                          -> unmodifiable List result
~~~

The diagram highlights a crucial property: **`groupingBy` determines keys before downstream `filtering` discards elements**. Therefore, a department with employees where everyone fails the filter can still appear with an **empty list**. Using `Stream.filter` **before** `groupingBy` would omit that department altogether.

This lesson belongs to the **Collector** chapter in the **FUNCTIONAL_PROGRAMMING** module. The topic connects pure functions, immutable data, higher-order functions, composition, data aggregation, differences between pure calculations and side effects, and trade-offs when applying functional style to software design.

After this lesson, you can:

- Explain `mapping`, `flatMapping`, `filtering`, and `collectingAndThen` as **collector adapters / downstream collectors**.
- Correctly write combinations with `groupingBy`, `partitioningBy`, `toMap` when appropriate, `toSet`, `toList`, and other collectors.
- Distinguish **transforming/filtering before grouping** from **transforming/filtering inside each group**, especially when empty results carry meaning.
- Distinguish **one element → one value** (`mapping`) from **one element → stream of 0..n values** (`flatMapping`).
- Use `collectingAndThen` to finalize results, guarantee structural unmodifiability when needed, and understand the limits of **shallow immutability**.
- Analyze collector characteristics, parallel processing capability, correctness, resources, ordering, and costs.
- Design tests that clearly exercise **empty-group semantics**, input independence, and finalized results.

Examples use Java 17; `mapping` and `collectingAndThen` have existed since Java 8, while `flatMapping` and `filtering` were introduced in Java 9.

## 1. Foundation: Nested Collectors and Transformations at Collection Time

In Java, a Stream pipeline is typically written as:

~~~text
Source -> map/filter/flatMap (intermediate) -> collect (terminal)
~~~

Example:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("Lan", "An", "Bình");

List<Integer> lengths = names.stream()
    .map(String::length)
    .collect(Collectors.toList());

System.out.println(lengths); // [3, 2, 4] (UTF-16 length of String)
~~~

Here `map` is a **stream intermediate operation**. With **`Collectors.mapping`**:

~~~java
List<Integer> sameLengths = names.stream()
    .collect(Collectors.mapping(
        String::length,
        Collectors.toList()
    ));

System.out.println(sameLengths); // [3, 2, 4]
~~~

Both produce the same result in this simple case. However, `Collectors.mapping` shines when **a higher-level grouping already exists**, such as `groupingBy`, and you want to transform **inside each group**:

~~~java
record Person(String name, String team) {}

List<Person> people = List.of(
    new Person("Lan", "A"),
    new Person("An", "A"),
    new Person("Bình", "B")
);

java.util.Map<String, List<Integer>> lengthsByTeam =
    people.stream().collect(Collectors.groupingBy(
        Person::team,
        Collectors.mapping(
            p -> p.name().length(),
            Collectors.toList()
        )
    ));

System.out.println(lengthsByTeam.get("A")); // [3, 2]
~~~

`groupingBy` still sees **the whole `Person`** to determine `team`, while **the inner group collector** receives the transformed lengths.

### 1.1. Collector as a Value Representing How to Collect

`Collector<T, A, R>` has three type parameters:

| Symbol | Meaning |
| --- | --- |
| `T` | Element type the collector receives |
| `A` | Intermediate accumulation container type |
| `R` | Result type after finalization |

A collector has conceptual components:

~~~text
supplier      () -> A
accumulator   (A, T) -> void
combiner      (A, A) -> A
finisher      A -> R
characteristics: properties of the collection strategy
~~~

Thanks to this, Java can allocate intermediate containers, collect branches of a parallel stream, and merge them under contract. A **downstream adapter** takes an existing collector and produces a **new collector**, changing the element type it accepts or the final result type.

### 1.2. What Do the Four Adapters Do?

| Adapter | Primary effect | Type-level view |
| --- | --- | --- |
| `mapping` | Converts each `T` into one `U` before collecting | `T → U → downstream(U)` |
| `flatMapping` | Turns each `T` into a `Stream<U>` and collects each `U` | `T → Stream<U> → downstream(U)` |
| `filtering` | Passes only `T` matching predicate to downstream | `T → 0 or 1 T` |
| `collectingAndThen` | Runs a finisher after the inner collector | `Collector<T,A,R> → Collector<T,A,RR>` |

Not every adapter changes the element type: `filtering` keeps `T` unchanged, while `collectingAndThen` typically keeps `T` and changes **the result type**.

## 2. Generic Signatures: Reading Types to Avoid Mismatching Layers

The simplified signatures below express the meaning of the overloads in `java.util.stream.Collectors`:

~~~java
// T -> U then collector of U
static <T, U, A, R> Collector<T, ?, R> mapping(
    Function<? super T, ? extends U> mapper,
    Collector<? super U, A, R> downstream
);

// T -> Stream<U>, then collect each U
static <T, U, A, R> Collector<T, ?, R> flatMapping(
    Function<? super T, ? extends Stream<? extends U>> mapper,
    Collector<? super U, A, R> downstream
);

// T -> T or skipped, downstream still receives T
static <T, A, R> Collector<T, ?, R> filtering(
    Predicate<? super T> predicate,
    Collector<? super T, A, R> downstream
);

// Accumulates R, then transforms into RR
static <T, A, R, RR> Collector<T, A, RR> collectingAndThen(
    Collector<T, A, R> downstream,
    Function<R, RR> finisher
);
~~~

These presented signatures use the appropriately imported `Collector`, `Function`, `Predicate`, and `Stream` types; exact wildcards and inference are declared in full in the Java API. The goal is to **understand type flow**, not copy static declarations into application code.

### 2.1. `mapping` Transforms Input; `collectingAndThen` Transforms Output

~~~text
mapping:
    T --mapper--> U --downstream--> R

collectingAndThen:
    T -----------downstream-------> R --finisher--> RR
~~~

The two operations cannot be swapped freely. `mapping` runs **per element**, whereas `collectingAndThen` runs **once on the collected result**, e.g., converting a `List` via `List.copyOf(...)` or building a report.

### 2.2. Recognizing Common Type Errors

~~~java
// Invalid: downstream expects String, but mapper returns Integer.
// Collectors.mapping(String::length, Collectors.joining(","))
~~~

`Collectors.joining()` accepts `CharSequence` to join into a string, whereas `String::length` returns `int` (boxed to `Integer`). To join lengths as strings:

~~~java
String joinedLengths = names.stream()
    .collect(Collectors.mapping(
        name -> Integer.toString(name.length()),
        Collectors.joining(",")
    ));

System.out.println(joinedLengths); // 3,2,4
~~~

`Collector`'s API design lets the compiler type-check layers cleanly. Let type errors surface where they belong rather than casting to `Object` or raw types and losing type safety.

## 3. `mapping`: Transforming Each Element Before Sending Downstream

A natural problem: group employees by department, but each group needs only **employee IDs**, not whole objects.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Employee(String id, String department, boolean active) {}

List<Employee> employees = List.of(
    new Employee("E1", "Tech", true),
    new Employee("E2", "Sales", true),
    new Employee("E3", "Tech", false)
);

Map<String, List<String>> idsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::id,
            Collectors.toList()
        )
    ));

System.out.println(idsByDepartment.get("Tech")); // [E1, E3]
~~~

`Employee::department` operates at the **grouping layer** and still receives `Employee`. `Employee::id` operates at the **downstream layer**, turning each `Employee` into `String`.

### 3.1. `mapping` Can Feed into a Set

~~~java
Map<String, java.util.Set<String>> uniqueIds = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toSet())
    ));
~~~

`toSet` uses `String` equality/hash to deduplicate. The `toSet` API **does not promise iteration order** or a concrete Set implementation.

### 3.2. `mapping` Does Not Automatically Handle Null

~~~java
// If Employee::id returns null, mapper still passes null downstream.
// Many downstream collectors reject null.
~~~

The bug usually lies not in `mapping` syntax, but in **the contract of the receiving collector**:

- `Collectors.toList()` does not promise business-level null handling as validation.
- `Collectors.toUnmodifiableList()` rejects null.
- `Collectors.joining()` does not carry business semantics of "skip missing values".
- For inputs that may lack an ID, decide whether to **filter**, **fail**, **assign a label**, or **represent with an optional type** before collecting.

### 3.3. `mapping` Is a Higher-Order Function

Instead of manually iterating a `List` and mutating a Map:

~~~java
Map<String, List<String>> result = new HashMap<>();
for (Employee e : employees) {
    result.computeIfAbsent(e.department(), key -> new ArrayList<>())
        .add(e.id());
}
~~~

We separate three ideas:

~~~text
classifier: Employee -> String
mapper:     Employee -> String
collector:  String -> List<String>
~~~

This reduces loop control boilerplate and clarifies intent. **It does not turn code pure by magic**: if `Employee::id` or the classifier reads mutable state, the pipeline still has hidden dependencies.

## 4. How `mapping` Differs from `Stream.map` Before `groupingBy`

When `map` runs **before grouping**, it changes the element type visible to the classifier.

~~~java
// Already mapped to String id, so department is no longer in the stream.
// employees.stream().map(Employee::id)
//     .collect(Collectors.groupingBy(Employee::department)); // Type error.
~~~

You could build an intermediate DTO holding both ID and department, though that adds extra work:

~~~java
record IdInDepartment(String department, String id) {}

Map<String, List<String>> sameResult = employees.stream()
    .map(e -> new IdInDepartment(e.department(), e.id()))
    .collect(Collectors.groupingBy(
        IdInDepartment::department,
        Collectors.mapping(IdInDepartment::id, Collectors.toList())
    ));
~~~

If both grouping data and stored data can be extracted from **the same original object**, downstream `mapping` is usually more direct.

### 4.1. When Is Mapping Before Grouping the Right Choice?

When **the entire pipeline** genuinely wants to operate on the new type, or when pre-grouping normalization **intentionally changes the grouping key**:

~~~java
record RawItem(String department, String id) {}

List<RawItem> raw = List.of(
    new RawItem(" tech ", "E1"),
    new RawItem("Tech", "E2")
);

record CanonicalItem(String department, String id) {}

Map<String, List<String>> canonical = raw.stream()
    .map(x -> new CanonicalItem(
        x.department().strip().toLowerCase(java.util.Locale.ROOT),
        x.id()
    ))
    .collect(Collectors.groupingBy(
        CanonicalItem::department,
        Collectors.mapping(CanonicalItem::id, Collectors.toList())
    ));

System.out.println(canonical.get("tech")); // [E1, E2]
~~~

Normalizing **the key** before the classifier makes sense when business rules say `" tech "` and `"Tech"` belong in the same group. Do not map only **downstream values** and assume `groupingBy`'s keys were normalized.

## 5. `flatMapping`: One Element Can Produce 0, 1, or Many Downstream Elements

Unlike `mapping`, `flatMapping`'s function returns a **`Stream<U>`**. The downstream receives **each element of the sub-stream**, not the `Stream` object itself.

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record Contributor(String team, String name, List<String> skills) {}

List<Contributor> contributors = List.of(
    new Contributor("Tech", "An", List.of("Java", "SQL")),
    new Contributor("Tech", "Lan", List.of("Java", "FP")),
    new Contributor("Sales", "Bình", List.of("CRM"))
);

Map<String, Set<String>> skillsByTeam = contributors.stream()
    .collect(Collectors.groupingBy(
        Contributor::team,
        Collectors.flatMapping(
            contributor -> contributor.skills().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(skillsByTeam.get("Tech")); // Set {Java, SQL, FP}
~~~

Each `Contributor` emits **0..n skills**. `toSet` collects them, deduplicating `"Java"`. Since `Set` makes no iteration-order promise, the comment notes the **set of elements** rather than claiming a printed order.

### 5.1. `mapping` Over a List Produces a Different Result

~~~java
Map<String, List<List<String>>> nested = contributors.stream()
    .collect(Collectors.groupingBy(
        Contributor::team,
        Collectors.mapping(
            Contributor::skills,
            Collectors.toList()
        )
    ));
~~~

For Tech, `nested` contains **two inner lists**:

~~~text
[
  [Java, SQL],
  [Java, FP]
]
~~~

Whereas `flatMapping(..., toList())` produces **one flat list**:

~~~text
[Java, SQL, Java, FP]
~~~

To remove duplicate skills, use `toSet`, `toCollection(TreeSet::new)`, or a `distinct` step with an appropriate contract.

### 5.2. Each Mapped Stream Is Consumed and Closed

`Collectors.flatMapping` consumes elements from the stream produced by the mapper and then **closes that stream after use** per the API contract. This matters when sub-sources hold resources:

~~~java
// Conceptual shape: each Contributor supplies a Stream<String>.
Collectors.flatMapping(
    contributor -> contributor.skills().stream(),
    Collectors.toList()
);
~~~

With ordinary `List.stream()`, closing involves no special resources. With streams wrapping files or sockets, **resource management, exceptions, and lifecycles** must be designed explicitly; never assume from a few pipeline lines that all I/O is safe or rolled back.

If the mapper returns **`null` instead of a Stream**, Java's `flatMapping` treats it as an empty stream by contract. Still, prefer a well-typed function returning `Stream.empty()` when there are no elements, rather than using null as an implicit signal.

### 5.3. `flatMapping` Is Not Optional/Monad `flatMap`

The idea of "turning a value into a context of values and flattening" resembles `flatMap` / `bind` in FP. Still, distinguish:

- `Stream.flatMap` is an **intermediate operation** on a Stream.
- `Collectors.flatMapping` is a **collector adapter** for collection.
- `Optional.flatMap` chains computations in a context of **0 or 1 value**, lacking the same API or properties as Stream.

Do not declare an arbitrary collector a Monad just because the method name contains `flatMapping`; correctness must rest on **the Collector contract** and **actual data shapes**.

## 6. How `flatMapping` Differs from `Stream.flatMap` Before Grouping

Example:

~~~java
// Flatten before grouping: Stream now contains only String skills,
// so department/team from employee is gone.
// contributors.stream()
//     .flatMap(c -> c.skills().stream())
//     .collect(Collectors.groupingBy(Contributor::team)); // Type mismatch.
~~~

If you want to flatten beforehand, you must carry the group information along:

~~~java
record SkillInTeam(String team, String skill) {}

Map<String, Set<String>> byFlatteningFirst = contributors.stream()
    .flatMap(c -> c.skills().stream()
        .map(skill -> new SkillInTeam(c.team(), skill)))
    .collect(Collectors.groupingBy(
        SkillInTeam::team,
        Collectors.mapping(SkillInTeam::skill, Collectors.toSet())
    ));
~~~

Results for **groups with at least one skill** can match downstream `flatMapping`, yet **empty skill lists** behave differently.

### 6.1. Group with 0 Sub-Elements: Critical Difference

~~~java
List<Contributor> sample = List.of(
    new Contributor("Tech", "An", List.of("Java")),
    new Contributor("Ops", "Mai", List.of())
);

Map<String, List<String>> afterGrouping = sample.stream()
    .collect(Collectors.groupingBy(
        Contributor::team,
        Collectors.flatMapping(
            c -> c.skills().stream(),
            Collectors.toList()
        )
    ));
// {Tech=[Java], Ops=[]} (Map key order is not guaranteed).
~~~

`"Ops"` has a Contributor, so `groupingBy` creates the group, and `flatMapping` emits **0 skills**. The group still exists with an empty list.

~~~java
Map<String, List<String>> beforeGrouping = sample.stream()
    .flatMap(c -> c.skills().stream()
        .map(skill -> new SkillInTeam(c.team(), skill)))
    .collect(Collectors.groupingBy(
        SkillInTeam::team,
        Collectors.mapping(SkillInTeam::skill, Collectors.toList())
    ));
// Only Tech=[Java], no Ops key.
~~~

This is a **semantic** difference, not just syntax or performance. If a report must display every group appearing in the source, even when a group has zero matching sub-elements, downstream `flatMapping` is the right fit.

## 7. `filtering`: Filtering After Entering a Downstream Collector

`Collectors.filtering(predicate, downstream)` forwards only elements satisfying the predicate to the downstream.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Employee(String name, String department, boolean active) {}

List<Employee> employees = List.of(
    new Employee("Lan", "Tech", true),
    new Employee("An", "Tech", false),
    new Employee("Mai", "Ops", false)
);

Map<String, List<Employee>> activeByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.toList()
        )
    ));

System.out.println(activeByDepartment.get("Tech").size()); // 1
System.out.println(activeByDepartment.get("Ops").size());  // 0
~~~

In this example, **`"Ops"` remains a key** because an Ops employee exists. Simply no Ops employee passed `filtering` to be accumulated into the list.

### 7.1. Semantics Differ from `Stream.filter` Before Grouping

~~~java
Map<String, List<Employee>> onlyActiveDepartments = employees.stream()
    .filter(Employee::active)
    .collect(Collectors.groupingBy(Employee::department));

System.out.println(onlyActiveDepartments.containsKey("Ops")); // false
~~~

`Stream.filter` **drops elements before the classifier runs**, so Ops never gets a chance to create a key.

| Requirement | Appropriate approach |
| --- | --- |
| Show only departments **with at least one active employee** | `Stream.filter` before `groupingBy` |
| Show **every department appearing in the source**, even with 0 active employees | `groupingBy(..., filtering(..., downstream))` |
| Keep every department in an **official catalog**, even departments with zero employees in the source | Need a separate department catalog and join metrics; `groupingBy` alone cannot invent unseen keys |

Note the last row: `groupingBy` creates a key only when **at least one source element** is mapped to that key by the classifier. If the source contains no `"Finance"` employee, downstream `filtering` cannot fabricate a `"Finance"` key.

### 7.2. With `partitioningBy`, Both Boolean Groups Always Exist

~~~java
Map<Boolean, List<Employee>> partition = employees.stream()
    .collect(Collectors.partitioningBy(
        Employee::active,
        Collectors.filtering(
            e -> e.name().length() > 2,
            Collectors.toList()
        )
    ));
~~~

`partitioningBy` returns both `true` and `false` keys by contract. Downstream `filtering` can make the list in one branch empty. This differs from `groupingBy`, which creates keys based on encountered data.

## 8. Should `filtering` Go Before or After `mapping`?

Layer order determines **the type the predicate receives**:

~~~text
filtering(Employee::active,
    mapping(Employee::name, toList()))

Employee -> predicate on Employee -> String name -> List<String>
~~~

~~~text
mapping(Employee::name,
    filtering(name -> name.length() > 2, toList()))

Employee -> String name -> predicate on String -> List<String>
~~~

Both are valid if types align, yet they check **different conditions**.

Example:

~~~java
Map<String, List<String>> namesOfActive = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.mapping(Employee::name, Collectors.toList())
        )
    ));
~~~

If filtering by **name length** after extracting the name:

~~~java
Map<String, List<String>> namesLongerThanTwo = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::name,
            Collectors.filtering(
                name -> name.length() > 2,
                Collectors.toList()
            )
        )
    ));
~~~

In the example, `"An"` fails the length condition. Placing **the predicate after the mapper** avoids writing `e -> e.name().length() > 2`, though avoid adding excessive layers just to save one expression.

### 8.1. Filter Early to Save Cost, Watch Out for Changing Key Sets

If extracting sub-data is expensive, a `Stream.filter` before `groupingBy` can cut work. Yet if the requirement is to **keep groups with zero totals**, that optimization alters **the result structure**.

Correctness outranks unmeasured performance tweaks. Define **empty-group cases** as part of the API contract and write tests for them.

## 9. `collectingAndThen`: Finalizing the Result After the Collector Finishes

`Collectors.collectingAndThen(downstream, finisher)` builds a new collector: let downstream collect first, then invoke a **finishing function** on the downstream's result.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> immutableNames = List.of("An", "Lan").stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));

System.out.println(immutableNames); // [An, Lan]
// immutableNames.add("Bình");       // UnsupportedOperationException
~~~

Unlike `mapping`, `List::copyOf` here **does not run per String**; it receives **the entire resulting List** once when the collector finishes.

### 9.1. Finalizing into a Domain DTO

~~~java
record PriceStats(long count, long totalCents) {}

record Sale(long cents) {}

record Box(long count, long sum) {}

PriceStats stats = List.of(
    new Sale(100),
    new Sale(200),
    new Sale(300)
).stream().collect(Collectors.collectingAndThen(
    Collectors.reducing(
        new Box(0, 0),
        sale -> new Box(1, sale.cents()),
        (a, b) -> new Box(
            Math.addExact(a.count(), b.count()),
            Math.addExact(a.sum(), b.sum())
        )
    ),
    box -> new PriceStats(box.count(), box.sum())
));

System.out.println(stats); // PriceStats[count=3, totalCents=600]
~~~

The `reducing` above uses **immutable `Box` values** and the merge returns a new `Box`; there is no shared mutable identity. With real data, validate totals, `long` bounds, error policies, and currencies.

`collectingAndThen` only **changes output shape**, without fixing arithmetic laws or conditions inside the inner collector.

### 9.2. Must Not Declare `IDENTITY_FINISH` When There Is a Real Finisher

Collectors with `Collector.Characteristics.IDENTITY_FINISH` allow the framework to treat the intermediate accumulation result as the final result without performing a meaningful conversion.

Because `collectingAndThen` **adds a finisher**, the returned collector **does not have** the `IDENTITY_FINISH` characteristic even if the initial downstream did. It is not merely a performance tag: skipping `List::copyOf` would leave the output potentially mutable, violating requirements.

### 9.3. Not Every Finisher Is Pure

~~~java
// Do not put critical business I/O into a finisher:
// Collectors.collectingAndThen(Collectors.toList(), result -> {
//     database.save(result);
//     return result;
// });
~~~

A finisher can throw an exception; a collection step **does not automatically roll back** writes sent to external systems. Collect data first, then have the application decide commits at a **boundary with error/transaction handling**.

## 10. Does `collectingAndThen` Create Deep Immutability?

No. `List.copyOf`, `Set.copyOf`, `Map.copyOf` create collections **disallowing structural modification**, yet element objects can remain mutable if not protected separately.

~~~java
import java.util.List;
import java.util.stream.Collectors;

final class MutableScore {
    int value;
    MutableScore(int value) { this.value = value; }
}

MutableScore score = new MutableScore(10);
List<MutableScore> results = List.of(score).stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));

// results.add(new MutableScore(20)); // UnsupportedOperationException
score.value = 99;
System.out.println(results.get(0).value); // 99
~~~

**Shallow immutability** protects collection structure, without preventing mutation via references to child objects.

### 10.1. `List.copyOf` and Null Data

~~~java
List<String> nullable = java.util.Arrays.asList("A", null, "B");

// List.copyOf rejects null:
// nullable.stream().collect(Collectors.collectingAndThen(
//     Collectors.toList(), List::copyOf));
~~~

If input can contain null, decide whether to **drop null**, **convert to an optional type**, or **fail validation**. Never assume a finisher building an immutable list will silently strip nulls.

### 10.2. `Collections.unmodifiableList` Only Creates a View

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(backing);

backing.add("B");
System.out.println(view); // [A, B]
~~~

If `backing` is retained and mutated, the view changes too. For an independent snapshot:

~~~java
List<String> snapshot = List.copyOf(backing);
~~~

`List.copyOf` may optimize by returning an already-eligible instance; what matters is **the unmodifiable contract and isolation from a mutable backing list**, not that it must allocate a new object every single time.

### 10.3. Making the Outer Map Unmodifiable While Inner Lists Stay Mutable?

~~~java
Map<String, List<String>> groups = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::name, Collectors.toList())
    ));

Map<String, List<String>> readonlyMap = Map.copyOf(groups);
~~~

`Map.copyOf` protects **the map entries**; the mutable `List<String>` values from `toList()` can still be modified through references to them if accessible.

To protect both **collection structure** levels, use `collectingAndThen` in the downstream to snapshot each list, then finalize the outer map. The case study presents the complete design.

## 11. Adapter Order Is Part of Semantics

Consider three logical chains:

~~~text
filtering(P,
    mapping(f,
        flatMapping(g, downstream)))

mapping(f,
    filtering(Q,
        flatMapping(g, downstream)))

flatMapping(g,
    filtering(Q,
        mapping(f, downstream)))
~~~

**They are not equivalent in general.** Predicates and mappers receive **the data type at their exact layer**. For example:

- `filtering(P, mapping(...))` runs `P` on **original T**.
- `mapping(f, filtering(Q,...))` runs `Q` on **U = f(T)**.
- `flatMapping(g, filtering(Q,...))` runs `Q` on **each element U of the sub-stream**, not on the original parent T record.

### 11.1. Skill-String Transformation Example

Suppose an employee has:

~~~text
[" Java ", " ", "SQL", "Java"]
~~~

We want to normalize and remove blank strings:

~~~java
Collectors.flatMapping(
    employee -> employee.skills().stream(),
    Collectors.mapping(
        skill -> skill.strip(),
        Collectors.filtering(
            skill -> !skill.isEmpty(),
            Collectors.toCollection(java.util.TreeSet::new)
        )
    )
)
~~~

Here:

1. `flatMapping` splits the List into Strings.
2. `mapping(String::strip)` normalizes.
3. `filtering(!isEmpty)` removes empty Strings **after normalization**.
4. `TreeSet` deduplicates and sorts by `String`'s natural order.

If you filtered **before** normalization using `!skill.isEmpty()`, `" "` would slip through because it is non-empty before `strip`. That is an easy semantic bug to introduce.

### 11.2. Input Types Change Across Layers

In the expression above:

~~~text
Employee
  -> Stream<String>
  -> stripped String
  -> non-empty String
  -> TreeSet<String>
~~~

Therefore, writing `Collectors.filtering(Employee::active, ...)` **after** `flatMapping` fails type checking: the downstream at that layer receives `String`, not `Employee`.

To filter active employees, place it as:

~~~java
Collectors.filtering(
    Employee::active,
    Collectors.flatMapping(
        employee -> employee.skills().stream(),
        Collectors.toList()
    )
)
~~~

## 12. Empty Groups: Comparison Table of Four Scenarios

Suppose the source contains:

~~~text
Team A: one active employee with ["Java"]
Team B: one inactive employee with ["SQL"]
Team C: one active employee with []
Team D: no employees in the source
~~~

Compare these pipelines:

| Pipeline | A | B | C | D |
| --- | --- | --- | --- | --- |
| `stream.filter(active)` then `groupingBy(team, mapping(...))` | Present | **No key** | Present, if C's employee stays in source | Absent |
| `groupingBy(team, filtering(active, mapping(...)))` | Present | **Key with empty result** | Present | Absent |
| `stream.flatMap(skills)` then group by carried team | Present | Present if inactive not filtered | **No key** | Absent |
| `groupingBy(team, flatMapping(skills.stream, ...))` | Present | Present if inactive not filtered | **Key with empty result** | Absent |

**Note on C:** if downstream only does `mapping(Employee::skills, toList())`, C contains an **empty skill list** as an element: the result can be `[[]]`. Using `flatMapping` to flatten skills gives C the result `[]`. Simply changing `mapping` to `flatMapping` alters the data semantics.

### 12.1. Why Are Empty Groups Valuable?

Management examples:

- A report needs to show **0 active employees** for a department that has employees who are all inactive.
- A skills report needs to show **the department exists yet has declared no skills**.
- Tests/APIs can distinguish **no source data for the group** from **group exists yet filtered data is empty**.

However, if the source has zero elements belonging to group D, `groupingBy` alone **cannot invent D**. To include every department from a catalog, **join with a known catalog** or supply corresponding input data.

## 13. Composition Example with `partitioningBy`

`partitioningBy` splits into two **true/false** groups and can accept a downstream collector.

~~~java
record Ticket(String id, boolean urgent, List<String> labels) {}

List<Ticket> tickets = List.of(
    new Ticket("T1", true, List.of("backend", "api")),
    new Ticket("T2", false, List.of("docs")),
    new Ticket("T3", true, List.of("api", "security"))
);

Map<Boolean, java.util.Set<String>> labelsByUrgency =
    tickets.stream().collect(Collectors.partitioningBy(
        Ticket::urgent,
        Collectors.flatMapping(
            ticket -> ticket.labels().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(labelsByUrgency.get(true));
// Set containing {backend, api, security}; iteration order not guaranteed.
~~~

`partitioningBy` always creates both boolean keys by contract, even if one side has no elements. With `groupingBy`, keys appear per the classifier on **source elements**, so the two APIs differ in resulting key sets.

### 13.1. Normalizing Labels in the Downstream Layer

~~~java
Map<Boolean, java.util.Set<String>> normalized = tickets.stream()
    .collect(Collectors.partitioningBy(
        Ticket::urgent,
        Collectors.flatMapping(
            ticket -> ticket.labels().stream(),
            Collectors.mapping(
                label -> label.strip().toLowerCase(java.util.Locale.ROOT),
                Collectors.toSet()
            )
        )
    ));
~~~

**Do not reuse the same pattern blindly for all text**: `Locale.ROOT` and `toLowerCase` suit certain technical tags; normalizing identifiers, person names, or natural-language text needs domain-specific policies.

## 14. Finisher, Result Types, and `Collector.Characteristics`

Adapters affect the Collector execution contract:

| Adapter | Effect on characteristics per API |
| --- | --- |
| `mapping` | Preserves downstream characteristics |
| `flatMapping` | Preserves downstream characteristics |
| `filtering` | Preserves downstream characteristics |
| `collectingAndThen` | Preserves downstream characteristics **except `IDENTITY_FINISH`** |

Three common characteristics:

- **`CONCURRENT`:** downstream accumulator may be called concurrently with the same container per contract.
- **`UNORDERED`:** collector does not promise to preserve input encounter order.
- **`IDENTITY_FINISH`:** accumulated result can be used directly as finalized result without a meaningful conversion.

**Preserving a characteristic does not automatically make your supplied lambdas thread-safe.** If mappers/predicates access mutable shared state, the pipeline can still suffer data races or unstable results.

### 14.1. Example of Why You Cannot Arbitrarily Attach CONCURRENT

~~~java
// Imagine a custom collector using ArrayList as its container
// yet marking Collector.Characteristics.CONCURRENT.
// The framework can invoke accumulator concurrently on the same ArrayList:
// unsafe, even if the source stream itself splits branches.
~~~

For standard collectors, the API selects appropriate characteristics. When writing custom `Collector.of`, the developer must prove correctness under supplier/accumulator/combiner/finisher laws and concurrent accumulation safety before declaring special flags.

### 14.2. `collectingAndThen` Can Run Inside Each Group

~~~java
Map<String, List<String>> frozenGroups = people.stream()
    .collect(Collectors.groupingBy(
        Person::team,
        Collectors.mapping(
            Person::name,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        )
    ));
~~~

In this case, `List.copyOf` finalizes **each group's list**, not once for the whole map. If `collectingAndThen` wraps **outside** `groupingBy`, the finisher receives **the completed Map**:

~~~java
Map<String, List<String>> frozenOuter = people.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.groupingBy(
            Person::team,
            Collectors.mapping(Person::name, Collectors.toList())
        ),
        Map::copyOf
    ));
~~~

`frozenOuter` is structurally unmodifiable as a map, yet the inner lists are not guaranteed immutable. **Finisher placement is a design decision**, not just syntax.

## 15. Complete Case Study: Skills Report by Department

### 15.1. Requirements and Input Invariants

Build a method receiving an employee list and returning:

~~~text
Map<Department, List<CanonicalSkill>>
~~~

Rules:

1. **Every department with employees in the source** must appear as a key.
2. Only skills of **active employees** are counted.
3. Each employee has **0 or more** String skills.
4. Skills are **stripped**, lowercased with `Locale.ROOT`, and then empty strings are dropped.
5. Within each department, skills are **unique** and **sorted ascending** by `String` natural ordering.
6. Returned lists and map **disallow structural modification**, and no internal mutable containers are exposed outward.
7. Never mutate the input list, never read a database, clock, or global variable when computing the report.

This policy **illustrates technical tags**, not normalization rules for human names or multilingual prose. `null` inputs, blank department IDs, and blank employee IDs are rejected in the constructor.

### 15.2. Standalone Java 17 Program

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class SkillReport {

    record Employee(
        String id,
        String department,
        boolean active,
        List<String> skills
    ) {
        Employee {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(department, "department");
            Objects.requireNonNull(skills, "skills");

            if (id.isBlank() || department.isBlank()) {
                throw new IllegalArgumentException("Blank id/department");
            }
            // String is immutable; List.copyOf protects list structure.
            // Null elements in skills will be rejected.
            skills = List.copyOf(skills);
        }
    }

    static Collector<Employee, ?, Map<String, List<String>>>
    reportCollector() {
        return Collectors.collectingAndThen(
            Collectors.groupingBy(
                Employee::department,
                LinkedHashMap::new,
                Collectors.filtering(
                    Employee::active,
                    Collectors.flatMapping(
                        employee -> employee.skills().stream(),
                        Collectors.mapping(
                            skill -> skill.strip()
                                          .toLowerCase(Locale.ROOT),
                            Collectors.filtering(
                                skill -> !skill.isEmpty(),
                                Collectors.collectingAndThen(
                                    Collectors.toCollection(TreeSet::new),
                                    List::copyOf
                                )
                            )
                        )
                    )
                )
            ),
            groups -> Collections.unmodifiableMap(
                new LinkedHashMap<>(groups)
            )
        );
    }

    static Map<String, List<String>> report(List<Employee> input) {
        Objects.requireNonNull(input, "input");
        return input.stream().collect(reportCollector());
    }

    public static void main(String[] args) {
        List<Employee> employees = List.of(
            new Employee(
                "E01", "Tech", true,
                List.of("Java", " FP ", "Java")
            ),
            new Employee(
                "E02", "Sales", false,
                List.of("CRM")
            ),
            new Employee(
                "E03", "Tech", true,
                List.of("Streams", "FP")
            ),
            new Employee(
                "E04", "Ops", false,
                List.of("Observability")
            ),
            new Employee(
                "E05", "Sales", true,
                List.of("SQL", "   ")
            )
        );

        Map<String, List<String>> result = report(employees);
        System.out.println(result);
        // {Tech=[fp, java, streams], Sales=[sql], Ops=[]}

        System.out.println(result.get("Ops").isEmpty()); // true
        System.out.println(result.containsKey("Ops"));    // true

        // Structural modification is rejected:
        // result.put("HR", List.of());           // Exception
        // result.get("Tech").add("spring");      // Exception

        System.out.println(employees.size()); // 5, source unchanged
    }
}
~~~

The program uses all four adapters:

- `filtering(Employee::active)` selects employees **after the department has been recorded**.
- `flatMapping(employee -> employee.skills().stream())` flattens skill lists into individual `String`s.
- `mapping(skill -> skill.strip().toLowerCase(Locale.ROOT))` normalizes each skill.
- `collectingAndThen(toCollection(TreeSet::new), List::copyOf)` finalizes **each group's list**, while `collectingAndThen(groupingBy(...), ...)` finalizes **the outer map**.

A `TreeSet` is used to **deduplicate and sort** in natural order. For the normalized sample strings, Tech's order is `"fp"`, `"java"`, `"streams"`.

### 15.3. Why Does Ops Still Have an Empty Result?

Data flow for Ops:

~~~text
Employee(E04, Ops, inactive, [Observability])
     |
     v
groupingBy department => creates key "Ops"
     |
     v
filtering(active) => rejects E04
     |
     v
downstream collector => receives no skills
     |
     v
empty TreeSet -> List.copyOf -> []
     |
     v
Map contains "Ops" -> []
~~~

If replaced by `employees.stream().filter(Employee::active).collect(groupingBy(...))`, **Ops would have no key**. The two results are not equivalent: **"department exists and currently has no active skills"** differs from **"no department in the result"**.

### 15.4. Why Filter Empty Strings After Mapping?

The active Sales employee has skills `"SQL"` and `"   "`. If `!skill.isEmpty()` were checked **before** `strip`, the whitespace-only string would pass because its length is > 0. The full pipeline **strips first**, then checks `!skill.isEmpty()`; hence Sales outputs only `"sql"`.

In another version, `skill.isBlank()` could be used before normalization, provided you understand the Unicode/whitespace policies of `isBlank` and `strip` so semantics are not inadvertently altered.

### 15.5. Two Layers of Immutability

~~~text
Intermediate collector:
  LinkedHashMap<String, TreeSet<String>>  (internal mutable)
          |
          | per-group finisher
          v
  LinkedHashMap<String, List<String>>     (unmodifiable Lists)
          |
          | outer finisher
          v
  unmodifiableMap<String, List<String>>   (unmodifiable Map)
~~~

`new LinkedHashMap<>(groups)` creates a **map copy**, and `Collections.unmodifiableMap` wraps that copy. There is no external handle to mutate the backing map from outside the method. Value lists are finalized by `List.copyOf`; they hold immutable `String` elements.

This differs from **only** using `Map.copyOf(groups)` if lists stayed mutable: protecting only the outer map leaves inner list structures exposed. `Map.copyOf` also makes no iteration-order promise; in this example we display in **first-seen department order**, so we use `LinkedHashMap` wrapped with a private backing copy.

### 15.6. Pure Behavior and Its Conditions

With inputs constructed through validating constructors and not mutated during collection, `report` behaves like a **pure function**:

- Same input list of values produces the same output map of values.
- Does not mutate the source, send emails, or query databases.
- Temporary collector mutation is **isolated**.
- Returned data cannot be modified via ordinary collection APIs.

This **does not mean the entire Stream API is pure by default**. If a mapper reads a clock or shared mutable object, logic depends on external state; if a finisher calls an external system, it produces side effects.

## 16. `collectingAndThen` vs. `Stream.toList` and `toUnmodifiableList`

When simply producing an unmodifiable list, several options look similar:

~~~java
List<String> a = names.stream().toList();

List<String> b = names.stream()
    .collect(Collectors.toUnmodifiableList());

List<String> c = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));
~~~

| Expression | Key semantics |
| --- | --- |
| `Stream.toList()` | Terminal operation returning a structurally unmodifiable List; permits null elements |
| `Collectors.toUnmodifiableList()` | Collector producing an unmodifiable List and **rejecting null** |
| `collectingAndThen(toList(), List::copyOf)` | Explicitly **attaches a finisher**; `List.copyOf` rejects null |

If you just want an unmodifiable list output with no nested collector, `Stream.toList()` is usually simplest. **`collectingAndThen` shines** when you need to:

- Finalize **each group's result**.
- Convert the result to another domain type/DTO.
- Apply a computation **after the downstream has finished collecting**.
- Wrap a map or set with a specific storage/immutability policy.

Do not stack `collectingAndThen` layers just so every line reads like a `Collector`. Keep code clear for the problem at hand.

### 16.1. A Finisher Can Compute Statistics from a List

~~~java
record NamesSummary(int count, List<String> names) {}

NamesSummary summary = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        values -> new NamesSummary(values.size(), List.copyOf(values))
    ));
~~~

The finisher inspects the entire intermediate list. On very large sources, this can consume significant memory; if only **counting** is needed, `Collectors.counting()` or a custom collector that does not retain elements is more efficient.

## 17. Distinguishing `mapping` and `flatMapping` for Missing Data

An `Optional<String>` can model a value that may be present or absent. Suppose employees have an **optional email**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

record Contact(String team, Optional<String> email) {}

List<Contact> contacts = List.of(
    new Contact("Tech", Optional.of("a@example.test")),
    new Contact("Tech", Optional.empty()),
    new Contact("Ops", Optional.empty())
);
~~~

Using `mapping(Contact::email, toList())`, Tech receives a list of **Optionals**, including `Optional.empty()`.

~~~java
Map<String, List<Optional<String>>> optionals = contacts.stream()
    .collect(Collectors.groupingBy(
        Contact::team,
        Collectors.mapping(Contact::email, Collectors.toList())
    ));
~~~

If you want only emails **actually present**, `Optional.stream()` (Java 9+) turns an Optional into a Stream of **0 or 1 element**:

~~~java
Map<String, Set<String>> emails = contacts.stream()
    .collect(Collectors.groupingBy(
        Contact::team,
        Collectors.flatMapping(
            contact -> contact.email().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(emails.get("Tech").size()); // 1
System.out.println(emails.get("Ops").isEmpty()); // true
~~~

`"Ops"` still exists with an empty Set because an Ops Contact exists in the source. **`flatMapping` preserves the existence of the grouped key**, even when mapped streams emit zero elements.

### 17.1. Can `filtering` Replace `flatMapping`?

~~~java
Map<String, List<String>> emailsOtherWay = contacts.stream()
    .collect(Collectors.groupingBy(
        Contact::team,
        Collectors.filtering(
            contact -> contact.email().isPresent(),
            Collectors.mapping(
                contact -> contact.email().orElseThrow(),
                Collectors.toList()
            )
        )
    ));
~~~

This also works if predicate and mapper stay consistent, yet it inspects the Optional twice. `flatMapping(Optional::stream)` directly expresses **0 or 1 output value**, making it cleaner once Optional is validated domain data.

## 18. Side Effects and the Laws of Collection

A nested collector must still obey the `Collector` contract: **supplier** creates a valid container; **accumulator** adds elements; **combiner** merges containers without data loss; **finisher** returns the right result.

Composed operations must maintain:

1. **Identity:** merging an accumulated container with a new empty container yields an equivalent result.
2. **Associativity:** splitting the stream into parts and accumulating/merging yields an equivalent result to accumulating in the required order.
3. **No shared interference:** mappers/predicates must not arbitrarily mutate the source or external variables accessed by other threads.

### 18.1. Broken Example: Mapper Writing to a Shared List

~~~java
List<String> audit = new java.util.ArrayList<>();

// Unsafe when switching to a parallel stream:
Map<String, List<String>> result = employees.parallelStream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(e -> {
            audit.add(e.id()); // shared mutation outside collector
            return e.id();
        }, Collectors.toList())
    ));
~~~

Here `Collectors.mapping` **does not manage** `audit`. It only manages the downstream collector's container. If a parallel stream runs callbacks concurrently, the shared `ArrayList` suffers data races; even sequentially, the audit log effect depends on traversal order and invocation frequency.

### 18.2. Better Example: Treat Audit Data as Output Data

If the goal is merely collecting IDs:

~~~java
Map<String, List<String>> ids = employees.parallelStream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toList())
    ));
~~~

If a **durable audit log** is required, perform confirmation/commits at an application boundary, or collect **events/write intents** as data and hand them to an I/O component afterward. `Collector` does not provide transactions or exactly-once guarantees for emails/logs.

### 18.3. Note on Stream Sources

Do not structurally mutate the source while it is being traversed:

~~~java
List<String> source = new java.util.ArrayList<>(List.of("A", "B"));

// Wrong: mutating source during traversal.
// source.stream().collect(Collectors.mapping(s -> {
//     source.add(s + "!");
//     return s;
// }, Collectors.toList()));
~~~

This violates **non-interference** of Stream callbacks and can cause `ConcurrentModificationException`, corrupted data, or undefined behavior under the API.

### 18.4. Do Not Confuse Internal Downstream Mutation with External Side Effects

~~~java
List<String> values = employees.stream()
    .collect(Collectors.mapping(
        Employee::id,
        Collectors.toList()
    ));
~~~

`toList` may use a mutable container **managed by the framework** and return the result. That mutation is an implementation detail of reduction. It is nothing like a callback calling `sharedList.add(...)` on an externally created object.

In FP thinking, **isolating mutation** can be a practical strategy to yield pure external behavior, rather than banning every mutable structure inside the runtime.

## 19. Parallel Streams: Ordering, Consistency, and Cost

Standard collectors are designed to work with Stream reduction, yet still require:

- Mappers and predicates are **stateless and non-interfering**.
- Input values and classifier keys do not change **during `collect`**.
- Downstream has **valid** characteristics when using custom collectors.
- Explicit **encounter-order** policy when results are lists/strings.
- Arithmetic merges obey **appropriate laws** and handle numeric limits.

### 19.1. Comparing Sequential and Parallel Grouping

~~~java
Map<String, List<String>> sequential = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toList())
    ));

Map<String, List<String>> parallel = employees.parallelStream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(Employee::id, Collectors.toList())
    ));

System.out.println(sequential.equals(parallel)); // true for sample stable data
~~~

Map equality checks **key and value equality**, independent of Map iteration order. When the downstream creates a List and the source stream has encounter order, list ordering is preserved per appropriate reduction contracts. Yet **one passing test on a few elements does not prove any custom collector is parallel-safe**.

### 19.2. `groupingByConcurrent` and Empty Results

~~~java
java.util.concurrent.ConcurrentMap<String, List<String>> concurrent =
    employees.parallelStream()
        .collect(Collectors.groupingByConcurrent(
            Employee::department,
            Collectors.filtering(
                Employee::active,
                Collectors.mapping(Employee::id, Collectors.toList())
            )
        ));
~~~

`groupingByConcurrent` is a concurrent and unordered collector; the group Lists **are not automatically guaranteed thread-safe for arbitrary mutations after `collect`**. Keys for departments whose employees are all filtered out can still remain, following **group first, filter downstream**.

If a report requires exact encounter order inside each list, **do not** swap regular grouping for `groupingByConcurrent` and implicitly expect the old order to hold.

### 19.3. Pre-Sorting vs. Using TreeSet

Two approaches:

~~~java
List<String> sorted = employees.stream()
    .map(Employee::id)
    .sorted()
    .toList();
~~~

and:

~~~java
java.util.Set<String> sortedSet = employees.stream()
    .map(Employee::id)
    .collect(Collectors.toCollection(java.util.TreeSet::new));
~~~

**Difference**: a sorted list **retains duplicate values**, while `TreeSet` **deduplicates by comparator**. In the case study, the requirement is "unique and sorted skills", so `TreeSet` fits; if all occurrences must be retained to count frequency, `TreeSet` would drop information.

### 19.4. When Is a Nested Collector Chain Too Complex?

Many layers can complicate generic inference, debugging, and readability. When that happens:

- Name the **classifier, predicate, mapper**.
- Extract the downstream collector into a **typed helper method returning `Collector`**.
- When multiple independent statistics are needed, consider `teeing` or a **custom collector**.
- When performance matters, measure the cost of `TreeSet`, sub-stream allocations, and finishers.
- For complex validation/invariants, extract validate/normalize steps into pure functions and collect already domain-typed data.

**Deeply nested `Collectors` are not automatically good architecture.** Favor well-typed models whose business rules are easy to read.

## 20. Performance and Resources

| Choice | Benefit | Trade-off to know |
| --- | --- | --- |
| Downstream `mapping` | Avoids intermediate DTO if classifier still uses original T | Mapper may run again if pipeline is recreated/re-run |
| Downstream `flatMapping` | Flattens sub-values while keeping parent group | Allocates/consumes sub-streams; manage resources |
| Downstream `filtering` | Keeps group key after rejecting elements | Can produce empty group results, using slight memory |
| `collectingAndThen(..., List::copyOf)` | Unmodifiable list result, cuts access to intermediate container | May allocate/copy after collecting; rejects null |
| `toCollection(TreeSet::new)` | Unique, ordered result | Insertion typically logarithmic cost; comparator-dependent |
| `groupingBy` with many keys | Clear grouping expression | Multiple intermediate maps/lists/sets; merge cost in parallel |

### 20.1. Sub-Element Counts Can Be Huge

A single record with millions of skills (or an infinite mapped stream) forces downstream `toList`/`toSet` to process massive data. `flatMapping` **does not impose a limit on its own**. If a record can yield an infinite stream, collection may never terminate.

Define source limits, deliberate `limit` bounds, batch processing, or a **bounded-memory** collector where appropriate.

### 20.2. `collectingAndThen` Copy Is Not Always Free

`List.copyOf` may create a fresh snapshot. `Collections.unmodifiableList` creates a view, yet if the backing list remains writable externally, the view is not independent. **Ownership semantics** matter more than a few bytes when APIs require immutability.

### 20.3. When Only a Sum or Count Is Needed

Avoid writing:

~~~java
long count = employees.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        list -> (long) list.size()
    ));
~~~

when you just want to count all elements. `employees.stream().count()` or `Collectors.counting()` (when nested inside grouping) is clearer and saves memory.

~~~java
Map<String, Long> activeCountByDept = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            Employee::active,
            Collectors.counting()
        )
    ));
~~~

A department with employees where none are active still receives **`0L`**; this is the semantic advantage of downstream `filtering`.

### 20.4. Do Not Confuse Arithmetic Merges with Ideal Associativity

If downstream uses `summingDouble`, grouping order of machine floating-point addition can alter low-order digits in parallel because floating point is not strictly associative. For money, use integers in the smallest unit, `BigDecimal`/`BigInteger`, or explicit rounding rules, and account for overflow.

A collector with a clean interface can still get business logic wrong if numeric representations, types, or aggregation algorithms do not fit.

## 21. Testing: Verifying Semantic Differences Properly

### 21.1. JUnit for the SkillReport Program

The example below assumes placement in the same package as `SkillReport` from section 15 with JUnit Jupiter on the classpath:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SkillReportTest {

    private static List<SkillReport.Employee> data() {
        return List.of(
            new SkillReport.Employee(
                "E1", "Tech", true, List.of(" Java ", "FP")
            ),
            new SkillReport.Employee(
                "E2", "Ops", false, List.of("CRM")
            ),
            new SkillReport.Employee(
                "E3", "Tech", true, List.of("fp", " ")
            )
        );
    }

    @Test
    void retainsGroupsWithNoAcceptedElements() {
        Map<String, List<String>> result = SkillReport.report(data());

        assertTrue(result.containsKey("Ops"));
        assertEquals(List.of(), result.get("Ops"));
    }

    @Test
    void normalizesAndDeduplicatesBeforeFinishing() {
        Map<String, List<String>> result = SkillReport.report(data());

        assertEquals(List.of("fp", "java"), result.get("Tech"));
    }

    @Test
    void exposesUnmodifiableStructures() {
        Map<String, List<String>> result = SkillReport.report(data());

        assertThrows(
            UnsupportedOperationException.class,
            () -> result.put("Other", List.of())
        );
        assertThrows(
            UnsupportedOperationException.class,
            () -> result.get("Tech").add("new")
        );
    }

    @Test
    void parallelAndSequentialAgreeOnValues() {
        List<SkillReport.Employee> employees = data();

        Map<String, List<String>> sequential =
            employees.stream().collect(SkillReport.reportCollector());
        Map<String, List<String>> parallel =
            employees.parallelStream().collect(SkillReport.reportCollector());

        assertEquals(sequential, parallel);
    }
}
~~~

These tests verify **output values**, **empty-group cases**, **normalization before filtering**, **structural immutability**, and **sequential/parallel equivalence**. They do not assert internal JDK container classes.

### 21.2. Testing Pre- vs. Post-Grouping Filtering

~~~java
List<SkillReport.Employee> onlyInactive = List.of(
    new SkillReport.Employee("E1", "Ops", false, List.of("CRM"))
);

Map<String, List<String>> withDownstreamFiltering =
    onlyInactive.stream().collect(SkillReport.reportCollector());

System.out.println(withDownstreamFiltering.containsKey("Ops")); // true

Map<String, List<SkillReport.Employee>> withStreamFiltering =
    onlyInactive.stream()
        .filter(SkillReport.Employee::active)
        .collect(Collectors.groupingBy(
            SkillReport.Employee::department
        ));

System.out.println(withStreamFiltering.containsKey("Ops")); // false
~~~

**Note:** this snippet is illustrative, placed in the same package with `List`, `Map`, `Collectors` imported. What must be verified is **the key set**, not just total skill count.

### 21.3. Testing Zero Sub-Elements

Given an active person with `skills = []`, `flatMapping` must produce a **group with an empty list**, not `[[]]`. This is a distinct property from "inactive employee".

~~~java
Map<String, List<String>> result = SkillReport.report(List.of(
    new SkillReport.Employee("E1", "Tech", true, List.of())
));

System.out.println(result.containsKey("Tech")); // true
System.out.println(result.get("Tech"));          // []
~~~

### 21.4. General Properties

For valid inputs:

- Every key in the result must correspond to at least one source employee's `department`.
- Every source `department` must appear in the result, even if downstream filters everything out.
- Every skill in the result must come from an **active employee** of that department.
- Every skill has been `strip`ped and normalized per policy; no empty strings remain.
- Within each list, skills are unique and sorted ascending by the chosen comparator.
- No method mutates the input list or input objects.
- Result disallows modifying collection structure.
- Sequential and parallel collection must match **in content** when sub-functions are pure and data is stable.

Generated tests should exercise **empty skills**, **inactive-only groups**, **duplicate skills**, **blank strings**, **distinct keys**, and **multiple employees per group**. A handful of fixed unit tests illustrate intent yet do not prove correctness for all possible inputs.

## 22. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`Collectors.mapping` is just a long name for `Stream.map`." | It is a **downstream collector adapter**, behaving differently especially inside grouping. |
| "`Collectors.flatMapping` returns nested Lists." | It flattens the mapped Stream and feeds **each element** to the downstream. |
| "`mapping` and `flatMapping` are identical if the mapper returns a List." | `mapping` passes **the whole List** down; `flatMapping` requires a Stream and flattens it. |
| "Filtering outside or inside grouping produces the same Map." | Groups whose elements are all filtered out will either **lack keys** or **retain keys with empty results**. |
| "Downstream filtering generates all department keys automatically." | Only keys **already produced by the classifier** can be retained. |
| "After `flatMapping`, predicates still receive the parent record." | Downstream predicates receive **elements of the mapped Stream**. |
| "`collectingAndThen` runs on every element." | It runs **after the downstream completes**, on result R. |
| "`collectingAndThen(toList(), List::copyOf)` makes all child objects immutable." | It protects only **List structure**, without deep-copying mutable objects. |
| "`Map.copyOf` makes List values immutable." | The outer Map cannot be modified, yet inner lists can remain mutable. |
| "Adding a finisher keeps `IDENTITY_FINISH`." | `collectingAndThen` drops the **`IDENTITY_FINISH`** characteristic. |
| "`flatMapping` does not close mapped streams." | The API closes each mapped stream after consumption; still manage I/O sources properly. |
| "`groupingByConcurrent` preserves list order." | It is a concurrent/unordered collector; never substitute it for encounter-order requirements. |
| "A mapper inside a collector may mutate a shared audit list." | That is an **external side effect**, risking races in parallel streams. |
| "When grouping, the finisher runs only once for the whole Map." | A finisher **at the downstream layer** runs per group; outside grouping, it runs on the whole Map. |
| "An unmodifiable result list guarantees identical output every run." | If mappers read mutable state/I/O, results still vary per invocation. |
| "Deeply nested collectors are always faster than `for` loops." | Measure allocation, mappers, merging, sorting, and memory costs. |
| "Order of `mapping` and `filtering` does not matter." | Filtering before vs. after normalization or type conversion can change the result. |

## 23. Practice Exercises with Solutions

### Exercise 1 — What Type Does `mapping` Produce?

Given:

~~~java
record Book(String category, String title) {}

List<Book> books = List.of(
    new Book("FP", "Haskell"),
    new Book("FP", "Java Streams"),
    new Book("DB", "SQL")
);
~~~

Write a collector producing `Map<String,List<String>>` by category, keeping only titles.

**Solution:**

~~~java
Map<String, List<String>> titles = books.stream()
    .collect(Collectors.groupingBy(
        Book::category,
        Collectors.mapping(Book::title, Collectors.toList())
    ));
~~~

The classifier uses `Book`; the downstream mapper turns `Book` into `String`.

### Exercise 2 — `flatMapping` vs. `mapping`

Each `Book` has `List<String> tags`. Grouping by category needs one **flat** list of tags. Which adapter do you use?

**Solution:** use `flatMapping(book -> book.tags().stream(), Collectors.toList())`. Using `mapping(Book::tags, toList())` would give each category `List<List<String>>` instead of `List<String>`.

### Exercise 3 — A Group with No Skills

An `"Ops"` employee has `skills = []`. After `groupingBy(department, flatMapping(skills.stream, toList()))`, does the map contain key `"Ops"`?

**Solution:** **Yes**, with value `[]`. `groupingBy` created the key from the employee, and downstream received zero skills.

### Exercise 4 — Difference Between Two Ways to Filter

There is only one `"Sales"` employee and that employee has `active=false`. Compare:

~~~java
employees.stream().filter(Employee::active)
    .collect(Collectors.groupingBy(Employee::department));
~~~

and:

~~~java
employees.stream().collect(Collectors.groupingBy(
    Employee::department,
    Collectors.filtering(Employee::active, Collectors.counting())
));
~~~

**Solution:** the first **omits the Sales key**; the second has **Sales → 0L**. Remember downstream filtering runs **after the classifier determines the group**.

### Exercise 5 — Can Finance Be Generated Automatically?

The source has no Finance employees, yet the report must display `"Finance" → []`. Is `groupingBy(..., filtering(...))` alone enough?

**Solution:** No. You need an external **department catalog** or a merge step to add missing keys. Downstream cannot create a key when no source element is classified into it.

### Exercise 6 — Filter Before or After `strip`?

Input is `"   "`. Two approaches:

~~~text
filtering(s -> !s.isEmpty(), mapping(String::strip, ...))

mapping(String::strip, filtering(s -> !s.isEmpty(), ...))
~~~

Which one removes whitespace-only strings?

**Solution:** **The second one**, because `strip` turns the string into `""` before the predicate checks `isEmpty()`. In the first approach, the pre-strip string is non-empty.

### Exercise 7 — How Many Times Does `collectingAndThen` Run?

With `groupingBy(team, collectingAndThen(toList(), List::copyOf))`, if there are three group keys, where does finisher `List.copyOf` apply?

**Solution:** It finalizes **each group's result**; when all three groups are created, each group is finalized. Do not use finisher invocation counts for mandatory side effects, as call counts and timing vary by collector and contract.

### Exercise 8 — Outer Map and Inner Lists

Given `Map<String,List<String>>` produced by `groupingBy(..., toList())`. After `Map.copyOf(map)`, can you assert the inner lists are immutable?

**Solution:** **No**. `Map.copyOf` creates an unmodifiable Map only; list values may remain mutable. Use downstream `collectingAndThen(toList(), List::copyOf)` to protect list structures, then finalize the outer map.

### Exercise 9 — Optional Email

A `Contact` has `Optional<String> email`. You want to drop absent values **inside each team group** while keeping teams that only have `Optional.empty`. What do you use?

**Solution:**

~~~java
Collectors.groupingBy(
    Contact::team,
    Collectors.flatMapping(
        c -> c.email().stream(),
        Collectors.toList()
    )
)
~~~

`Optional.stream` yields 0 or 1 `String`; grouping creates keys from Contact before downstream flattens emails.

### Exercise 10 — Custom Characteristic

Why must `collectingAndThen(toList(), List::copyOf)` not retain `IDENTITY_FINISH`?

**Solution:** The finisher **changes the output semantics**: from a potentially mutable accumulation container to an unmodifiable list. Skipping the finisher would break the contract; the new collector therefore drops `IDENTITY_FINISH`.

### Exercise 11 — Parallel Case

In `mapping(e -> { audit.add(e.id()); return e.id(); }, toList())`, `audit` is an `ArrayList` created outside the stream. What danger arises when switching to parallel?

**Solution:** Multiple mappers can append to the same unsynchronized `ArrayList`, causing races and erratic results. The collector manages only **its own downstream container**, not `audit`. Collect IDs as data instead; handle auditing at a boundary layer with its own contract.

### Exercise 12 — Case Study: Predict Output

Given:

~~~text
E1: Tech, active,   ["Java", " FP "]
E2: Tech, active,   ["java", "SQL"]
E3: Sales, inactive,["CRM"]
~~~

Rules: group by department, filter active, flatten skills, strip + lowercase, deduplicate, sort ascending, finalize to list. What is the result?

**Solution:** `"Tech" → ["fp","java","sql"]` and `"Sales" → []`. Sales keeps its key because `groupingBy` saw employee E3 before downstream rejected them.

### Exercise 13 — Why TreeSet Differs from Sorted List

If skill inputs contain `"Java"` twice, how does using `TreeSet` as downstream collector differ from `toList` followed by `sorted()`?

**Solution:** `TreeSet` **deduplicates by comparator** and sorts; sorting a `List` **preserves duplicate elements**. Choose based on requirement: unique set vs. frequency-preserving list.

### Exercise 14 — Placing Finishers at the Right Layer

Need a `Map<String,List<String>>` where both map structure and group lists disallow modification. Where do the finishers go?

**Solution:** a finisher **inside the downstream** to convert each group list to `List.copyOf(...)`; and a finisher **outside `groupingBy`** to convert the map into an unmodifiable map (e.g., `Map.copyOf` when iteration order is unimportant, or a `LinkedHashMap` copy wrapped in `Collections.unmodifiableMap` when insertion order must be preserved).

### Exercise 15 — Recognizing Memory Cost

A report needs only the count of active employees per department. Should you use `groupingBy(..., filtering(active, toList()))` and call `.size()` on each list, or downstream `counting()`?

**Solution:** `groupingBy(department, filtering(active, counting()))` expresses the requirement directly and **avoids retaining every `Employee` in lists**. Departments with employees where none are active still appear with `0L`.

## 24. Downstream Collector Design Checklist

Before choosing an expression, ask:

1. **What is the output?** `List`, `Set`, `Map`, statistics, DTO, or domain value?
2. **What type must the classifier see?** Will `map`/`flatMap` too early lose grouping info?
3. **Do you want to keep keys with empty groups?** Use downstream `filtering`/`flatMapping` when generated keys must be preserved.
4. **Must groups absent from the source still appear?** If yes, a separate key catalog or merge step is required.
5. **One element to one or many values?** `mapping` for one value; `flatMapping` for 0..n.
6. **Is the order of normalization and filtering steps right?** On which layer's type and value does the predicate run?
7. **Can the mapped Stream be infinite or hold closeable resources?** Are there bounds and I/O lifecycle management?
8. **At which level does the finisher run?** Per group or for the entire Map?
9. **Must the output be immutable?** Distinguish collection structure from mutable element objects.
10. **Could there be nulls?** `List.copyOf`, `Map.copyOf`, `toUnmodifiableList` have specific rules.
11. **Are there ordering requirements?** `TreeSet`, `LinkedHashMap`, `toSet`, `groupingByConcurrent` differ.
12. **Are callbacks pure, stateless, and non-interfering?** Do they touch external state or mutate the source?
13. **Are Collector characteristics accurate?** Especially `CONCURRENT` and `IDENTITY_FINISH`.
14. **Does parallel actually help?** Have you measured grouping, merging, sorting, and sub-stream allocation overhead?
15. **Must individual elements be stored?** If only counting/summing, pick downstream `counting`, `summing...`, or a tailored collector.
16. **Have you tested empty groups, duplicates, null, sorting, sequential/parallel, and immutability?**

**Core takeaway:** `mapping`, `flatMapping`, `filtering`, and `collectingAndThen` are **collector composition blocks** that separate *where to group data*, *how to transform/filter data inside each group*, and *under what contract to finalize results*. `mapping` transforms each element, `flatMapping` flattens sub-elements, `filtering` drops elements **after groups are determined**, and `collectingAndThen` changes the shape or mutability **of the final result**. Choosing the right layer determines the difference between **"no group"** and **"group exists with an empty result"**. In Functional Programming thinking, solid architecture means **easy-to-reason sub-functions, protected output data, collector-managed internal mutation, and side effects placed at system boundaries**.
