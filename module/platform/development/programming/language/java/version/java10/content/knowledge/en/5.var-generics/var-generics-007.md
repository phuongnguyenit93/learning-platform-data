# `var` with List, Set, Map, and Nested Generic Types in Java

*Topic: Java 10 — `var` and generics. The rules in this lesson still apply in Java 17+ and modern Java versions.*

## 1. What Does `var` with Generics Actually Mean?

Starting in Java 10, `var` enables **static type inference for local variables** from the initializer expression. If the expression has a generic type such as `List<String>`, `Set<Integer>`, or `Map<String,Integer>`, a variable declared with `var` still retains that type information. `var` does not create dynamic variables, does not convert types to `Object` by default, and does not disable the compiler's generic checking.

~~~java
var names = List.of("Lan", "Mai");       // List<String>
var years = Set.of(2024, 2025);         // Set<Integer>
var scores = Map.of("Lan", 9, "Mai", 8); // Map<String, Integer>
~~~

The generic signatures of `List.of`, `Set.of`, and `Map.of` let the compiler determine types based on the arguments. Therefore:

~~~java
var names = List.of("Lan", "Mai");
String first = names.get(0);  // Valid
// names.add(123);           // Type error: List<String> does not accept Integer
~~~

However, `names.add("An")`, even though **correctly typed**, still throws `UnsupportedOperationException` at runtime: lists created by `List.of` cannot be modified. These are two different aspects: **generic type** is checked at compile time, while collection mutability depends on the collection's contract.

Compare:

~~~java
List<String> a = List.of("Java", "SE");
var b = List.of("Java", "SE");
~~~

Both `a` and `b` have static type `List<String>`. `var` only omits the type at the local variable declaration site.

## 2. `var` with `List<E>`

### 2.1. Type inference from elements

~~~java
var langs = List.of("Java", "Kotlin"); // List<String>
var primes = List.of(2, 3, 5);        // List<Integer>
var flags = List.of(true, false);    // List<Boolean>
~~~

In these examples, the list's element type is clear from the arguments. `List.of` returns an **unmodifiable** list, forbids `null` elements, and allows duplicate equal elements. `var` does not alter those characteristics.

A mutable list can be created by providing the type parameter in the initializer expression:

~~~java
var editable = new ArrayList<String>(); // ArrayList<String>
editable.add("Java");

var copy = new ArrayList<>(List.of("Java", "SE")); // ArrayList<String>
copy.add("JDK"); // Valid, copy is mutable
~~~

Notice the **declared type** of `editable` is `ArrayList<String>`, not `List<String>`. If you want the local variable to have the interface type, write `List<String> editable = new ArrayList<>();`. This choice can help keep code less coupled to the implementation class.

### 2.2. Empty lists and target type

~~~java
var empty = List.of();             // List<Object>
List<String> names = List.of();    // List<String>
var typed = List.<String>of();     // List<String>
~~~

When using `var`, there is no target type on the left to tell `List.of()` that the intended elements are `String`. For a factory without arguments, it infers `Object`. Writing the type on the left or using a **type witness** `<String>` makes the intent clear.

`List.copyOf(collection)` accepts a typed collection and creates an unmodifiable list containing the elements at the time of the call:

~~~java
var mutableNames = new ArrayList<>(List.of("Lan", "Mai")); // ArrayList<String>
var snapshot = List.copyOf(mutableNames);               // List<String>
mutableNames.add("An");
// snapshot still contains "Lan", "Mai"
~~~

Calling `copyOf` does not guarantee deep copying of reference elements; it only guarantees the collection structure cannot be modified, subject to API caveats.

## 3. `var` with `Set<E>`

~~~java
var ids = Set.of(1, 2, 3);                 // Set<Integer>
var roles = Set.of("dev", "reviewer");     // Set<String>
var sortedIds = new TreeSet<>(ids);        // TreeSet<Integer>
~~~

`Set.of` creates an unmodifiable set, rejects `null`, and rejects duplicate elements in the factory call (throwing `IllegalArgumentException`). **The iteration order of elements in `Set.of` is not guaranteed**, so do not write tests depending on the string order of `Set.toString()`.

If predictable ascending output for integers is needed:

~~~java
var ids = Set.of(20, 10, 30);
var sortedIds = new TreeSet<>(ids);
System.out.println(sortedIds); // [10, 20, 30]
~~~

`TreeSet` provides the sorting behavior, not `var`. For empty sets: `var emptySet = Set.of();` infers `Set<Object>`; you can write `Set<String> emptySet = Set.of();` or `var emptySet = Set.<String>of();` if `Set<String>` is desired.

## 4. `var` with `Map<K, V>`

~~~java
var prices = Map.of("apple", 5, "pear", 7); // Map<String, Integer>
Integer applePrice = prices.get("apple");
~~~

`Map.of` returns an unmodifiable map, forbids `null` keys/values, and forbids duplicate keys at creation. `Map.of("a",1)` does not become a `HashMap`; applications should not rely on the concrete internal class name of the map.

If a mutable `Map` is needed:

~~~java
var counts = new HashMap<String, Integer>(); // HashMap<String,Integer>
counts.put("a", 1);
counts.put("b", 2);

var seeded = new HashMap<>(Map.of("x", 10)); // HashMap<String,Integer>
seeded.put("y", 20);
~~~

The type of the `var` variable in both cases still preserves the type arguments. An empty map without key/value information will infer more broadly:

~~~java
var emptyMap = Map.of();             // Map<Object, Object>
Map<String, Integer> typed = Map.of(); // Map<String, Integer>
var typed2 = Map.<String, Integer>of(); // Map<String, Integer>
~~~

If the variable must have a concrete type, provide the type information in the initializer or declare the type on the left.

## 5. Most Common Pitfall: Diamond `<>` Without a Target Type

Side by side:

~~~java
List<String> names = new ArrayList<>();          // List<String>
Map<String, Integer> counts = new HashMap<>();   // Map<String,Integer>
~~~

The left-hand side has an explicit type, so diamond `<>` can infer generic arguments from the **target type**. However:

~~~java
var names = new ArrayList<>(); // ArrayList<Object>
var counts = new HashMap<>();  // HashMap<Object, Object>
~~~

`var` on the left supplies no target type. The constructors have no parameters to constrain generics, so they infer `Object`. This is a **parameterized type with `Object`**, distinct from a raw type.

~~~java
var mixed = new ArrayList<>(); // ArrayList<Object>
mixed.add("Java");
mixed.add(42);                 // Compiles because both String and Integer are Object
Object value = mixed.get(0);
~~~

This snippet runs, yet it is usually not the `List<String>` type the developer wanted. You cannot call `mixed.get(0).toUpperCase()` directly because the element's static type is `Object`.

Ways to avoid this:

~~~java
var names = new ArrayList<String>();                   // ArrayList<String>
var names2 = new ArrayList<>(List.of("Java", "SE"));     // ArrayList<String>
List<String> names3 = new ArrayList<>();                // List<String>

var counts = new HashMap<String, Integer>();           // HashMap<String,Integer>
Map<String, Integer> counts2 = new HashMap<>();         // Map<String,Integer>
var counts3 = new HashMap<>(Map.of("a", 1));            // HashMap<String,Integer>
~~~

**Rule:** only use `var` with an empty diamond when the right-hand expression has enough context to determine the intended generic type. If there is no data source or constraint yet, write the type arguments explicitly or declare the interface on the left.

### Distinguishing from raw types

~~~java
var raw = new ArrayList();     // Raw ArrayList: omits type arguments
var objects = new ArrayList<>(); // ArrayList<Object>: still a parameterized type
~~~

Raw types weaken type-checking guarantees and can lead to unchecked warnings. `ArrayList<Object>` still uses generics, though `Object` is too broad if a strictly `String` list is needed. Avoid both when data truly requires a specific type.

## 6. Nested Generic Types Are Still Fully Inferred

### 6.1. List of lists

~~~java
var lines = new ArrayList<List<String>>();
// Static type: ArrayList<List<String>>

lines.add(List.of("Java", "SE"));
var firstLine = lines.get(0);  // List<String>
var firstWord = firstLine.get(0); // String
~~~

`var` on each line preserves generic information from its corresponding expression: `lines.get(0)` has type `List<String>`, so `firstWord` has type `String`. No step turns it into `Object`.

### 6.2. Map containing List containing Set

~~~java
var teams = new HashMap<String, List<Set<Integer>>>();
// Static type: HashMap<String, List<Set<Integer>>>

teams.put("backend", List.of(Set.of(10, 20), Set.of(30)));

var groups = teams.get("backend"); // List<Set<Integer>>
var firstGroup = groups.get(0);   // Set<Integer>
var anyId = firstGroup.iterator().next(); // Integer; does not predict value
~~~

Type relationships:

| Expression | Static Type |
| --- | --- |
| `teams` | `HashMap<String, List<Set<Integer>>>` |
| `teams.get("backend")` | `List<Set<Integer>>` |
| `groups.get(0)` | `Set<Integer>` |
| `firstGroup.iterator()` | `Iterator<Integer>` |
| `firstGroup.iterator().next()` | `Integer` |

At runtime, `teams.get("unknown")` can be `null`. `var` does not automatically check for null and does not make `get` return an `Optional`. If a key may be missing, check with `containsKey`, `getOrDefault`, or handle `null` according to the business contract.

Each collection keeps its own rules: `List` preserves element positions, whereas `Set.of` makes no iteration order promise. If ordered output for a set is needed, create `new TreeSet<>(firstGroup)`.

### 6.3. Types from a method's generic signature

~~~java
// The following are two members inside the same class:
static Map<String, List<Set<Integer>>> loadTeams() {
    return Map.of("backend", List.of(Set.of(1, 2)));
}

void inspect() {
    var teams = loadTeams(); // Map<String, List<Set<Integer>>>
    var groups = teams.get("backend"); // List<Set<Integer>>
}
~~~

The method signature `loadTeams()` already defines the return type, so local `var` uses that type. **This is an illustrative code snippet to be placed inside a class**, not a standalone Java file; the full runnable program is in Section 7.

Method return types and field types must be declared explicitly. `var` is used for local variables, not for writing `var loadTeams()` or a field `var teams`.

## 7. Complete Java 17+ Program and Exact Output

The following example covers `List`, `Set`, `Map`, diamond, nested types, and verifying inferred types via explicit generic method parameters.

~~~java
// File: VarGenericCollectionsDemo.java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class VarGenericCollectionsDemo {
    public static void main(String[] args) {
        var names = List.of("Lan", "Mai");           // List<String>
        var roles = Set.of("developer", "reviewer");   // Set<String>
        var scores = Map.of("Lan", 9, "Mai", 8);     // Map<String, Integer>

        var editableNames = new ArrayList<>(names);   // ArrayList<String>
        editableNames.add("An");

        var noHint = new ArrayList<>();                // ArrayList<Object>
        noHint.add("x");
        noHint.add(10);

        var teams = new HashMap<String, List<Set<Integer>>>();
        teams.put("team", List.of(Set.of(1, 2), Set.of(3)));

        var groups = teams.get("team");               // List<Set<Integer>>
        var firstGroupSorted = new TreeSet<>(groups.get(0));
        var memberCount = groups.stream().mapToInt(Set::size).sum();

        System.out.println("names = " + names);
        System.out.println("roles size = " + roles.size());
        System.out.println("score Lan = " + scores.get("Lan"));
        System.out.println("editable names = " + editableNames);
        System.out.println("diamond values = " + noHint);
        System.out.println("group count = " + groups.size());
        System.out.println("member count = " + memberCount);
        System.out.println("first group sorted = " + firstGroupSorted);

        verifyNames(names);
        verifyScores(scores);
        verifyTeams(teams);
    }

    static void verifyNames(List<String> names) { }
    static void verifyScores(Map<String, Integer> scores) { }
    static void verifyTeams(Map<String, List<Set<Integer>>> teams) { }
}
~~~

Save the file with the exact name `VarGenericCollectionsDemo.java`. You can compile targeting Java 17 language level on a modern JDK and then run:

~~~bash
javac --release 17 VarGenericCollectionsDemo.java
java VarGenericCollectionsDemo
~~~

Standard output:

~~~text
names = [Lan, Mai]
roles size = 2
score Lan = 9
editable names = [Lan, Mai, An]
diamond values = [x, 10]
group count = 2
member count = 3
first group sorted = [1, 2]
~~~

Explanation:

1. `names` has static type `List<String>`, so it can be passed to `verifyNames(List<String>)`. `scores` has type `Map<String,Integer>`, so it passes to `verifyScores(Map<String,Integer>)`.
2. `roles` is checked via `size()`, not via `Set.of`'s unstable iteration order.
3. `editableNames` has type `ArrayList<String>`, so `"An"` can be added while leaving the original `names` list unchanged.
4. `noHint` illustrates diamond inferring `ArrayList<Object>` and accepting both strings and integers. This type is valid but less strict when an application specifies storing strings.
5. `teams` has type `HashMap<String,List<Set<Integer>>>`, compatible with `verifyTeams`'s parameter `Map<String,List<Set<Integer>>>`.
6. `groups` is `List<Set<Integer>>`; group count is 2, total set elements is 2 + 1 = 3. `TreeSet` sorts the first set into `[1, 2]` so output does not depend on `Set.of` iteration order.
7. The three `verify...` methods have empty bodies and are called purely to demonstrate that **the compiler checks generics right at the call site**. If types were lost, the program could not compile those calls.

## 8. `var` Does Not Change Generics Rules

### 8.1. Generic invariance still applies

~~~java
var integers = List.of(1, 2, 3); // List<Integer>

// Invalid: List<Integer> is not a subtype of List<Number>.
// List<Number> numbers = integers;

// Valid when needing to read values as Number:
List<? extends Number> numbers = integers;
Number first = numbers.get(0);
~~~

Even though `Integer` is a subtype of `Number`, `List<Integer>` is not a subtype of `List<Number>`. `var` does not make Java generics covariant.

### 8.2. Lists mixing multiple types may infer a hard-to-read common type

~~~java
var mixed = List.of(1, 2.5, "hello");
~~~

The compiler infers a common type fitting the arguments according to least upper bound rules; **do not assume the result is `List<Number>`**. If you want to hold different kinds of numbers:

~~~java
List<Number> numbers = List.of(1, 2.5);
~~~

If business logic genuinely permits numbers and strings in one collection:

~~~java
List<Object> items = List.of(1, 2.5, "hello");
~~~

Choose type arguments intentionally, avoiding overly broad collections merely because the initializer expression is short.

### 8.3. Type erasure does not disappear

Generics are primarily checked at compile time, and `var` does not make Java retain a `List<String>` type that can be checked directly with `instanceof` at runtime. For example, `instanceof List<String>` is not a valid runtime check for an arbitrary list object; you can check `instanceof List<?>` and then inspect elements as needed.

Do not use `var` expecting the JVM to know generic parameters that were erased at runtime. This is a Java generics mechanism, independent of local-variable type inference.

### 8.4. Lambdas need a clear target type

~~~java
// Invalid: lambda expression has no target type from var.
// var length = text -> text.length();

// Valid: functional interface provides the target type.
java.util.function.Function<String, Integer> length =
        text -> text.length();
~~~

Because `var` provides no left-hand target type, a standalone lambda or method reference is insufficient to infer a local variable's type in that way. When the type needs to be clearly established, write the functional interface or an appropriately typed expression.

## 9. When Should You Use `var` with Collections?

| Situation | Suggested Style | Goal |
| --- | --- | --- |
| Factory with clearly typed elements | `var names = List.of("A", "B");` | Keeps `List<String>`, concise and readable |
| Set with clear type | `var ids = Set.of(1, 2);` | Keeps `Set<Integer>` |
| Map with clear key/value | `var scores = Map.of("a", 1);` | Keeps `Map<String,Integer>` |
| Empty collection with diamond | `List<String> names = new ArrayList<>();` | Avoids accidental `ArrayList<Object>` |
| Empty collection while wanting `var` | `var names = new ArrayList<String>();` | Explicit type argument |
| Copy from an already-typed source | `var names = new ArrayList<>(source);` | Infers from `source` |
| Nested generics from constructor | `var teams = new HashMap<String,List<Set<Integer>>>();` | Preserves nested type arguments |
| Nested values from method | `var teams = loadTeams();` | Avoids repeating long types when method signature is clear |
| Field / return type / parameter | `Map<String,List<Set<Integer>>> ...` | Keeps API contract explicit |
| Collection holding mixed types | Consider explicit `List<Number>` or `List<Object>` | States intent and type bounds clearly |

Good practice: give variables descriptive names such as `scoresByName` or `groupsByTeam`; use `var` when readers can tell the type at a glance from the initializer. With deep or empty type arguments, explicit type declarations are sometimes **easier to maintain**.

## 10. Common Misconceptions

- **"`var` erases generics so any object can go into `List<String>`."** False. The expression's generic type is still statically checked.
- **"`var list = new ArrayList<>()` is `ArrayList<String>` because only strings are added later."** False. Later `add` calls do not go back and change the originally inferred type: here it is `ArrayList<Object>`.
- **"Diamond `<>` and raw constructor `new ArrayList()` are completely identical."** False. One has inferred type arguments, while the other uses a raw type.
- **"`var` guarantees the collection is mutable."** False. `List.of`, `Set.of`, and `Map.of` are unmodifiable; `ArrayList` and `HashMap` are mutable.
- **"`Set.of` always prints in exact argument order."** False. Use a collection with guaranteed order or sort before printing.
- **"`HashMap<String,List<Set<Integer>>>` turns into `Map<Object,Object>` when declared with `var`."** False. If the right-hand side has full type arguments, `var` preserves that type.
- **"`var` automatically handles `null` from `Map.get`."** False. Code still must handle the possibility of a missing key.
- **"`var` allows using `List<Integer>` as `List<Number>`."** False. Generic invariance does not change.
- **"`var` works for fields or method return types."** False. This inference is for local variable positions permitted by the grammar.

## 11. Exercises with Answers

**Exercise 1.** Determine the static types:

~~~java
var a = List.of("A", "B");
var b = Set.of(1, 2);
var c = Map.of("x", true);
~~~

**Answer:** `a` is `List<String>`, `b` is `Set<Integer>`, `c` is `Map<String,Boolean>`.

**Exercise 2.** Why do the following two declarations yield different types?

~~~java
var first = new ArrayList<>();
List<String> second = new ArrayList<>();
~~~

**Answer:** `first` is `ArrayList<Object>` due to having no target type information; `second` has declared type `List<String>` and diamond infers `String` from the target type.

**Exercise 3.** Write a local variable `byTeam` of type `HashMap<String,List<Integer>>` while still using `var`.

**Answer:**

~~~java
var byTeam = new HashMap<String, List<Integer>>();
~~~

**Exercise 4.** With `var teams = new HashMap<String,List<Set<Integer>>>();`, what type does `teams.get("backend")` have?

**Answer:** `List<Set<Integer>>`; the expression can return `null` if the corresponding key does not exist yet.

**Exercise 5.** Do `var empty = List.of();` and `List<String> typed = List.of();` have the same static type?

**Answer:** No. `empty` has type `List<Object>`; `typed` has type `List<String>`.

**Exercise 6.** Does `var names = List.of("A"); names.add("B");` have the right generic type, and does it run?

**Answer:** `add("B")` matches the `String` type at compile time, yet at runtime it will throw `UnsupportedOperationException` because `List.of` creates an unmodifiable list.

**Exercise 7.** Is `var integers = List.of(1,2); List<Number> n = integers;` valid?

**Answer:** No. `List<Integer>` cannot be assigned directly to `List<Number>`. You can use `List<? extends Number> n = integers;` to read as `Number`.

**Exercise 8.** Why should you not compare `Set.of(2,1).toString()` against a fixed order?

**Answer:** `Set.of` does not guarantee iteration order. When ordered output is needed, use `new TreeSet<>(ids)` or sort a list of the elements before printing.

## 12. Official References

- [JLS §14.4.1 — Local Variable Declarators and Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4.1): rules for inferring `var` from the initializer expression's type in a standalone context.
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): goals, scope, and limitations since Java 10.
- [dev.java — Using the Var Type Identifier](https://dev.java/learn/language-basics/using-var/): official guide on `var` for local variables.
- [Java SE API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), [Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html), [Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): contracts and generic types of collection factories.
- [Java SE API — ArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html), [HashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html), [TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html): constructors, data types, and ordering.
- [JLS §4.5 — Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): invariance of type arguments and Java generics rules.

**Key conclusion:** `var` can preserve the exact types `List<String>`, `Set<Integer>`, `Map<String,Integer>`, or deeply nested types. Look at the **initializer expression** to see whether the compiler has enough data to infer type arguments. Especially with `new ArrayList<>()`, `new HashMap<>()`, and empty factories, choose concrete types upfront to avoid unintended `Object`.
