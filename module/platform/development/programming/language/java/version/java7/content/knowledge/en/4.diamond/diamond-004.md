# Declaring Collections and Nested Generics with the Diamond Operator `<>` in Java

## 1. Why Are Generics and the Diamond Operator Needed?

A `Collection` manages multiple elements; a `Map` manages key–value pairs. When a program needs to store a list of names, scores per student, or multi-level data, it is important for the compiler to know the **element type** at each level. That is the role of *generics*:

```java
List<String> names;
Map<String, Integer> ages;
Map<String, List<Integer>> scores;
```

- `List<String>`: each element of the list is a `String`.
- `Map<String, Integer>`: keys are `String`, values are `Integer`.
- `Map<String, List<Integer>>`: keys are `String`; **each value is a list of `Integer`**, not a single number.

To instantiate a collection object, Java allows the **diamond operator `<>`** on the constructor call, for example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
```

The empty `<` and `>` in `new ArrayList<>()` mean: **the compiler infers the appropriate type argument from context**, which here is `String`. You still declare the type explicitly on the left-hand side so readers know what data is stored in the list.

Diamond was introduced in Java 7 and **remains recommended in modern Java** whenever context is clear enough. It makes declarations more concise and avoids repeating long generic expressions on both sides. Diamond is a **compile-time type-checking and inference** convenience; it does not generate a new collection class and does not turn generics into objects carrying separate runtime type parameters.

> Key point: **Diamond applies at the constructor** (`new ArrayList<>()`, `new HashMap<>()`), while type parameters on variables, fields, method parameters, and return types must still be stated accurately according to the data type contract.

## 2. Syntax for Declaring Simple Collections

Standard declarations used in Java 17+:

```java
import java.util.*;

List<String> names = new ArrayList<>();
Set<String> tags = new HashSet<>();
Map<String, Integer> ages = new HashMap<>();
List<Long> ids = new ArrayList<>();
Map<String, Boolean> switches = new LinkedHashMap<>();
```

These are **statements placed inside a method or appropriate declaration context**; to compile standalone, place them in a Java class. In general software development, prefer **interface types** (`List`, `Set`, `Map`) on the left-hand side and choose implementations (`ArrayList`, `HashSet`, `HashMap`, `LinkedHashMap`, etc.) on the right-hand side. That lets you change implementations later when requirements evolve.

Example:

```java
List<String> tasks = new ArrayList<>();
tasks.add("Build");
tasks.add("Test");
// tasks.add(100); // Compile error: an Integer element does not belong in List<String>
```

`String`, `Integer`, and `Long` are reference types. Generics **do not accept primitive types** directly: write `List<Integer>` instead of `List<int>`, and `Map<String, Long>` instead of `Map<String, long>`. When adding an `int` to a `List<Integer>`, Java automatically boxes it (autoboxing) into an `Integer`.

Differences among several collections:

| Declaration | Main guarantee | Implementation notes |
| --- | --- | --- |
| `List<String> list = new ArrayList<>();` | Indexed list, allows duplicate elements | `ArrayList` is typically convenient for index-based reading/iteration |
| `Set<String> set = new HashSet<>();` | No duplicate elements per `equals`/`hashCode` rules | `HashSet` does not guarantee iteration order |
| `Map<String, Integer> map = new HashMap<>();` | Each key maps to one value | `HashMap` does not guarantee iteration order |
| `Map<String, Integer> map = new LinkedHashMap<>();` | Key–value mapping, preserves insertion order by default | Useful when deterministic output order is needed |

Implementation choice depends on business requirements. Diamond does not affect ordering, mutability, storage structure, or algorithmic complexity.

## 3. Nested Generics: Reading from Outside In

### 3.1. List of lists

```java
List<List<String>> groups = new ArrayList<>();
```

Layer-by-layer interpretation:

1. The outer `List<...>` holds multiple **groups**.
2. Each group is a `List<String>`.
3. Each element inside a group is a `String`.

Usage example:

```java
List<List<String>> groups = new ArrayList<>();
groups.add(new ArrayList<>(List.of("Lan", "Minh")));
groups.add(new ArrayList<>(List.of("An")));

String firstName = groups.get(0).get(0); // "Lan"
int numberOfGroups = groups.size();       // 2
int firstGroupSize = groups.get(0).size(); // 2
```

This is a Java 17+ example because it uses `List.of` (available since Java 9). `List.of("Lan", "Minh")` creates a list that **does not allow structural modification**. The `new ArrayList<>(...)` constructor creates a new **mutable** list, allowing calls such as `groups.get(0).add("Hoa")`. Do not mistake `List.of` and `new ArrayList<>(List.of(...))` for having the same mutability.

### 3.2. Map with List values

```java
Map<String, List<Integer>> scores = new HashMap<>();
```

Accurate reading:

- The outer `Map` maps a `String` (person's name) to a `List<Integer>` (scores).
- The inner `List<Integer>` holds multiple `Integer` values.
- In `new HashMap<>()`, diamond infers **both type arguments**: `String` for the key and `List<Integer>` for the value.

Illustrative statements:

```java
Map<String, List<Integer>> scores = new HashMap<>();

scores.put("Lan", new ArrayList<>(List.of(9, 10)));
scores.put("Minh", new ArrayList<>(List.of(8)));

List<Integer> lanScores = scores.get("Lan");
int firstScore = lanScores.get(0); // 9
```

When calling `get` with a missing key, the result can be `null`. Therefore, calling `.add(...)` directly without checking or initializing the value can throw `NullPointerException`.

A convenient way to look up and initialize a list at the same time is `computeIfAbsent`:

```java
scores.computeIfAbsent("Lan", key -> new ArrayList<>()).add(7);
```

If there is no list for `"Lan"` yet, the lambda creates a new `ArrayList` and stores it in the map; if a non-null value already exists, it returns that list so the score can be added. In the `new ArrayList<>()` expression inside the lambda, the element type `Integer` is inferred from the value type `List<Integer>` of `scores`.

### 3.3. Multi-level Map and List

Suppose we need to store data by **year → student name → list of scores**:

```java
Map<String, Map<String, List<Integer>>> scoresByYear
        = new LinkedHashMap<>();
```

Visualizing the type layers:

```text
Map<String, Map<String, List<Integer>>>
 ├─ outer key: String                    (year)
 └─ outer value: Map<String, List<Integer>>
     ├─ inner key: String                 (student)
     └─ inner value: List<Integer>
         └─ element: Integer               (score)
```

Adding a score without repeating long type names at each constructor:

```java
Map<String, Map<String, List<Integer>>> scoresByYear
        = new LinkedHashMap<>();

scoresByYear
        .computeIfAbsent("2026", year -> new LinkedHashMap<>())
        .computeIfAbsent("Lan", name -> new ArrayList<>())
        .add(9);
```

The first expression initializes `Map<String, List<Integer>>` for the year when needed; the second initializes `List<Integer>` for the student; finally `9` is added to the list. Each diamond operator uses **the specific type context of its own constructor**; not all `<>` on the same line represent the same type.

Since Java 7, consecutive closing generic brackets like `>>>` in `Map<String, Map<String, List<Integer>>>` are parsed normally. In a type argument context, this closes three generic levels, **not** the unsigned right-shift operator.

## 4. Standalone Runnable Example with Nested Collections

The following example uses nested `List` and `Map`, `LinkedHashMap` for deterministic printed order, and diamond both in direct constructors and inside lambdas.

Create **`DiamondCollectionsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class DiamondCollectionsDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        names.add("Minh");

        Map<String, List<Integer>> scores = new LinkedHashMap<>();
        scores.computeIfAbsent("Lan", key -> new ArrayList<>()).add(9);
        scores.computeIfAbsent("Lan", key -> new ArrayList<>()).add(10);
        scores.computeIfAbsent("Minh", key -> new ArrayList<>()).add(8);

        List<List<String>> groups = new ArrayList<>();
        groups.add(new ArrayList<>(List.of("Lan", "Minh")));
        groups.add(new ArrayList<>(List.of("An")));

        Map<String, Map<String, List<Integer>>> byYear
                = new LinkedHashMap<>();

        byYear.computeIfAbsent("2026", year -> new LinkedHashMap<>())
              .computeIfAbsent("Lan", key -> new ArrayList<>())
              .add(9);

        System.out.println("names = " + names);
        System.out.println("scores = " + scores);
        System.out.println("groups = " + groups);
        System.out.println("byYear = " + byYear);
        System.out.println("Lan total = " + scores.get("Lan")
                .stream().mapToInt(Integer::intValue).sum());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 DiamondCollectionsDemo.java
java DiamondCollectionsDemo
```

Verified output:

```text
names = [Lan, Minh]
scores = {Lan=[9, 10], Minh=[8]}
groups = [[Lan, Minh], [An]]
byYear = {2026={Lan=[9]}}
Lan total = 19
```

Explanation:

- `names` has type `List<String>`; the constructor `new ArrayList<>()` infers `String`.
- `scores` has type `Map<String, List<Integer>>`. Each time a score is added, `computeIfAbsent` returns `List<Integer>`, so only values compatible with `Integer` under type rules can be added.
- `groups` has type `List<List<String>>`; each element of the outer list is indeed a list of names.
- `byYear` has three generic levels. Both lambdas with diamond are inferred from the map's value type at the level being accessed.
- `LinkedHashMap` preserves insertion order, so `scores` prints `Lan` before `Minh`; `HashMap` does not promise such ordering.
- `mapToInt(Integer::intValue).sum()` converts `Integer` objects to primitive ints to sum them; `9 + 10 = 19`.

## 5. How Does Diamond Infer Types?

The syntax:

```java
Map<String, List<Integer>> values = new HashMap<>();
```

allows the compiler to determine the type to instantiate from the target type `Map<String, List<Integer>>`. One way to read it is: request a `HashMap` instance with `String` keys and `List<Integer>` values.

Type inference is not limited to variable assignments. Modern Java can also use **method call context** or **return types**:

```java
// These snippets belong inside a Java class with appropriate imports.
static Map<String, List<Integer>> newScoreMap() {
    return new HashMap<>();
}

static void acceptNames(List<String> names) {
    System.out.println(names.size());
}

static void example() {
    acceptNames(new ArrayList<>());
}
```

In `return new HashMap<>()`, the return type enables map type inference. In `acceptNames(new ArrayList<>())`, the parameter type `List<String>` enables inference of `ArrayList`'s element type. Inference has limits and must satisfy generic bounds; if context is insufficient, you may occasionally need to declare type arguments more explicitly.

A demonstration of compile-time type checking:

```java
List<String> names = new ArrayList<>();
names.add("Lan");
// names.add(123); // Does not compile: Integer cannot be added to List<String>
```

Diamond does not "skip" type safety: the compiler still uses `List<String>` to check elements, parameter types, and return values.

## 6. Distinguish Diamond from `var`

`var` is local variable declaration syntax supported since Java 10. It asks the compiler to infer the **variable's** type from its initializer expression. Diamond, on the other hand, infers the **constructor's** type arguments from context. When combining both, be careful:

```java
var unknown = new ArrayList<>();
unknown.add("Lan");
unknown.add(42);
```

Here `unknown` is inferred as `ArrayList<Object>` because no concrete element type comes from the left-hand side. Both `add` calls are valid, yet the program has lost the intent that the list contains only `String`.

If you want a strongly typed list of names, choose one of two approaches:

```java
List<String> names = new ArrayList<>();   // Clear type directly at declaration
var otherNames = new ArrayList<String>();  // Specify type explicitly at constructor
```

Both remain valid syntax in modern Java. Prefer the first style for **nested generics** because reading the data type from left to right is usually easier to verify:

```java
Map<String, List<Integer>> results = new HashMap<>();
```

Do not write `var results = new HashMap<>();` if the goal is a map with strictly constrained keys and values: without other context, the type parameters can be inferred too broadly (such as `Object`).

## 7. Going Further: Nested Generics and Wildcards

Generics in Java are **invariant** in their type parameters. Even though `Integer` is a subclass of `Number`, `List<Integer>` is not automatically treated as a `List<Number>`:

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Compile error
```

This preserves type safety: if the invalid assignment above were accepted, code could add a `Double` into a list declared to allow only `Integer`.

If you only need to **read numbers** from a list, you can use a wildcard:

```java
List<? extends Number> numbers = new ArrayList<Integer>();
Number first = null;
if (!numbers.isEmpty()) {
    first = numbers.get(0);
}
```

`? extends Number` lets you work with a list of some subtype of `Number`, but you cannot arbitrarily call `numbers.add(3)` because the compiler does not know which concrete subtype the list actually holds. In the example, `new ArrayList<Integer>()` already has an explicit type argument; you could also assign an existing `List<Integer>` variable to `List<? extends Number>`. When designing an API to **read from a list**, `? extends T` may be appropriate; when you need to **write values of type T into a list**, consider `? super T` according to actual usage rules.

With nested generics, do not equate these forms:

```java
List<List<Integer>> a = new ArrayList<>();
List<? extends List<Integer>> b = a;
```

`a` holds exact values of element type `List<Integer>`; `b` views the outer list as a list whose elements are an unknown subtype of `List<Integer>`, which restricts adding elements. Diamond does not alter wildcard rules or type relationships.

For the common case of declaring nested collections where all elements are controlled by your program, concrete type arguments like `Map<String, List<Integer>>` are usually all you need; add wildcards only when the API genuinely requires that flexibility.

## 8. Mutable and Immutable Collections

Diamond is used in **constructor calls**, whereas modern convenience factory methods like `List.of`, `Set.of`, and `Map.of` do not use the `new` keyword or diamond:

```java
List<String> fixed = List.of("Lan", "Minh");
List<String> editable = new ArrayList<>(fixed);
editable.add("An");
```

- `fixed` is an unmodifiable collection; adding an element to it throws `UnsupportedOperationException`.
- `editable` is a new list supporting add/remove operations because it uses the `ArrayList` constructor.
- The constructor `new ArrayList<>(fixed)` makes a **shallow** copy of the list: if elements are mutable objects, it does not deep-copy each individual object.

`List.of` also rejects `null` elements. With nested generics, decide explicitly whether each level needs to be mutable; for instance, `List<List<String>>` does not guarantee that every inner list is mutable just because the outer type is `List`.

There is no difference in **mutability** between `new ArrayList<String>()` and `new ArrayList<>()` once both expressions are type-checked with the same type: diamond merely removes repeated type parameters in source code.

## 9. Common Errors and How to Fix Them

| Error or misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| `List<> names = new ArrayList<>();` | Diamond does not replace declaring type parameters on the left-hand side | `List<String> names = new ArrayList<>();` |
| `new ArrayList<>` | Constructor invocation requires parentheses `()` | `new ArrayList<>()` |
| `List<int> numbers` | Generics do not accept primitive types | `List<Integer> numbers` |
| `Map<String, List<Integer>> x = new HashMap<String, List<String>>();` | Value type `List<String>` differs from `List<Integer>` | Use `new HashMap<>()` with the proper declaration |
| `List<List<String>> groups` then adding `List<Integer>` | The two type levels are incompatible | Add `List<String>` for each group |
| `map.get(key).add(value)` when `key` does not exist | `get` can return `null` | Initialize with `computeIfAbsent` or check explicitly |
| `var names = new ArrayList<>();` expecting `List<String>` | Missing type context, typically infers `ArrayList<Object>` | Declare `List<String> names = new ArrayList<>();` |
| Using raw type `List names = new ArrayList();` | Loses type information and can cause warnings or runtime cast failures | Use `List<String> names = new ArrayList<>();` |
| Assuming `HashMap` has fixed iteration order | `HashMap` does not guarantee order | Use `LinkedHashMap` when insertion order is a requirement |
| Adding to a list created by `List.of` | The list does not allow modification | Use `new ArrayList<>(List.of(...))` |
| Thinking `new ArrayList<>(source)` performs a deep copy | The constructor only copies element references | Copy mutable elements individually when truly needed |

Another common error in Java generics is trying to create a **generic array** directly:

```java
// List<String>[] rows = new List<String>[3]; // Compile error
```

If you need a collection of `String` lists, you normally use `List<List<String>> rows = new ArrayList<>();` for flexible management. Java applies *type erasure* to most generic information at runtime, so a `List<String>` and a `List<Integer>` are both `List` at runtime check level, even though the compiler distinguishes and checks them in source code. Do not use `instanceof List<String>` to check erased type parameters; use `instanceof List<?>` instead when checking the container type.

## 10. Designing Clear Types When Nesting Gets Too Deep

Being able to declare a type like:

```java
Map<String, Map<String, List<Integer>>> byYear = new HashMap<>();
```

does not mean you should always add more nesting levels. When data represents clear domain concepts such as **year, student, and grade record**, creating a class or `record` for each concept makes field names and data rules much clearer.

Java 17+ example:

```java
record StudentScores(String student, List<Integer> grades) {}

Map<String, List<StudentScores>> scoresByYear = new HashMap<>();
```

`record` in the example gives a named data type for a score record. A `record` by itself does not make the `grades` list immutable; if data must not be mutated, make a defensive copy, such as with `List.copyOf` after checking `null` requirements.

Additionally, when a multi-level `Map` structure may encounter missing keys, consider encapsulating `null` handling, initialization, and update rules in a well-named method instead of repeating complex `get`/`put` chains in multiple places.

## 11. Exercises and Answers

**Exercise 1.** Declare a `Map` mapping a course code (`String`) to a list of student names (`List<String>`), using diamond at the constructor.

**Exercise 2.** How should you read the type `List<Map<String, Set<Integer>>>`? Which type parameters belong to the outer list, middle map, and inner set?

**Exercise 3.** Given `Map<String, List<Integer>> scores = new HashMap<>();`, add score 10 for key `"Lan"`, even if the key does not exist yet.

**Exercise 4.** Why does `var data = new ArrayList<>();` not constrain elements to `String`? Write two ways to constrain the element type.

**Exercise 5.** Given `List<String> a = List.of("Lan");`. Why does `a.add("Minh")` fail at runtime? How do you create a mutable list using diamond?

**Answers:**

1. `Map<String, List<String>> studentsByCourse = new HashMap<>();`.
2. The outer list holds `Map<String, Set<Integer>>` items; each map maps a `String` to a `Set<Integer>`; the inner set holds distinct `Integer` values.
3. `scores.computeIfAbsent("Lan", key -> new ArrayList<>()).add(10);`.
4. `var` infers its type from `new ArrayList<>()` without an explicit element context, resulting in `ArrayList<Object>`. Use `List<String> data = new ArrayList<>();` or `var data = new ArrayList<String>();`.
5. `List.of` returns an unmodifiable list. Create `List<String> b = new ArrayList<>(a);` and then call `b.add("Minh")`.

**Takeaway:** Declare the full type of nested collections on the left-hand side; use **diamond `<>`** at the constructor so the compiler infers type parameters and avoids syntactic repetition. Always distinguish outer vs. inner types, mutable vs. unmodifiable lists, type inference with `var`, and generic bounds so modern Java code stays both concise and type-safe.
