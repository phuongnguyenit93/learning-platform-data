# Java 10 – Impact of Empty Collections on `var` and Generics Type Inference

> **Scope:** Java 10 → `var and generics` → `Impact of empty collections on type inference`. Focuses on generics rules, diamond (`<>`), generic factories, and local-variable type inference still used in Java 17+ and modern JDKs. `var` was added in Java 10; `List.of`/`Set.of`/`Map.of` appeared in Java 9, `List.copyOf` in Java 10, and `Stream.toList` in Java 16. Examples using higher versions are explicitly noted.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Correctly predict the types of `var list = new ArrayList<>();`, `var list = List.of();`, `var list = Collections.emptyList();`, and similar empty factories.
2. Explain why an **empty collection** provides no elements as clues for generic type inference, and why lacking a **target type** when using `var` easily leads to `Object`.
3. Distinguish `List<Object>` from `List<String>`, `List<?>`, and raw `List`; avoid overly broad types that weaken compile-time checking.
4. Specify the desired type using explicit declarations, constructor type arguments, **type witnesses** for generic methods, already-typed parameters, or method signatures.
5. Recognize that **emptiness**, **unmodifiability**, and generic type are three independent aspects.
6. Apply the rules to `List`, `Set`, `Map`, `Optional`, `Stream`, arrays, and certain special collections.
7. Compile and run Java 17+ examples to independently verify inferred types, output values, and API limitations.

## 2. Core Idea: Without Elements, Where Does Type `T` Come From?

Consider two declarations:

~~~java
var first = new ArrayList<>(List.of("Java")); // infers ArrayList<String>
var second = new ArrayList<>();               // infers ArrayList<Object>
~~~

In the first declaration, the constructor parameter is a collection carrying `String` information. The compiler has enough constraints to infer the element type.

In the second declaration, only `new ArrayList<>()` is seen: the diamond `<>` contains no type argument, and the constructor receives no elements or typed collection to constrain `T`. On the left of `var`, no specific target type such as `List<String>` is given either. For `ArrayList`, the type parameter's bound is `Object`, so the common result is `ArrayList<Object>`.

~~~java
var elements = new ArrayList<>(); // ArrayList<Object>
elements.add("A");                // valid because String is Object
elements.add(42);                 // also valid because Integer is Object
System.out.println(elements);    // [A, 42]
~~~

**Common mistake:** Believing the first `elements.add("A")` call will cause the compiler to infer `ArrayList<String>`. Inference already finished **at the declaration statement**; subsequent statements do not change the variable's type.

A collection of size 0 **does not necessarily** carry element type `Object`. If the creation site still has type information (in the declaration, type witness, constructor, method, or another argument), the result can still be `List<String>` or `Set<Integer>`. The key is **missing information about `T` in the inference context**, not the emptiness of the collection itself.

## 3. How Do `var` and Target Typing Work?

### 3.1. With a target type: the compiler infers from the left-hand side

~~~java
List<String> names = new ArrayList<>();
List<String> labels = List.of();
List<String> cached = Collections.emptyList();
~~~

These declarations are valid: the left-hand side explicitly states the expected type is `List<String>`, so diamond and generic factories have a **target context** to determine the type argument as `String`, even though the list is initially empty.

With diamond, you could write the longer `new ArrayList<String>()`, but `new ArrayList<>()` is clear and sufficient when the left-hand side already supplies `List<String>`.

### 3.2. Without a concrete target type: `var` relies on a standalone expression

~~~java
var names = new ArrayList<>();      // ArrayList<Object>
var labels = List.of();             // List<Object>
var cached = Collections.emptyList(); // List<Object>
~~~

With a `var` declaration, the initializer expression is typed as a standalone expression according to local-variable type inference rules. There is no left-hand side like `List<String>` acting as a target type. When a generic method/constructor does not receive enough constraints from arguments, the compiler typically uses the broadest suitable bound, such as `Object`.

Comparison:

| Declaration | Inferred Type / Result | Deciding Factor |
| --- | --- | --- |
| `List<String> a = new ArrayList<>();` | `List<String>`; instance `ArrayList<String>` | Target type on the left |
| `var a = new ArrayList<>();` | `ArrayList<Object>` | No target type or argument providing `T` |
| `var a = new ArrayList<String>();` | `ArrayList<String>` | Type argument written explicitly |
| `List<String> a = List.of();` | `List<String>` | Generic factory receives target type |
| `var a = List.of();` | `List<Object>` | Factory has no elements and lacks target type |
| `var a = List.<String>of();` | `List<String>` | Type witness specifies `T` |
| `var a = List.of("A");` | `List<String>` | Element `"A"` provides the type |
| `var a = new ArrayList<>(List.of("A"));` | `ArrayList<String>` | Constructor receives collection with `String` elements |

Note: The type of a variable declared with `var` can be a concrete implementation, such as `ArrayList<String>`, instead of the `List<String>` interface. When a design requires **depending on the interface**, a `List<String> a = ...` declaration remains valuable.

### 3.3. Diamond is not the same as a raw type

Compare:

~~~java
var typedBroad = new ArrayList<>(); // ArrayList<Object>, valid generic type
var raw = new ArrayList();          // raw ArrayList, omits type argument
~~~

`ArrayList<Object>` is a parameterized type and is still checked generically by Java when used in APIs; raw `ArrayList` loses many type checks and can trigger `unchecked` warnings. Inferring `Object` may sometimes miss the intended purpose, yet it is **not synonymous** with using a raw type. Avoid creating new raw collections in modern Java code.

## 4. Why Cannot `List<Object>` Be Used in Place of `List<String>`?

Java generics are **invariant**: even though `String` is a subtype of `Object`, `List<String>` is not a subtype of `List<Object>`, and `List<Object>` is not `List<String>` either.

~~~java
var items = new ArrayList<>();  // ArrayList<Object>

// List<String> strings = items; // Compile ERROR
// consumeStrings(items);        // ERROR if consumeStrings(List<String>)

List<Object> objects = items;   // VALID
objects.add("hello");
objects.add(10);
~~~

Because `items` is `ArrayList<Object>`, it cannot be passed to an API requiring `List<String>`, **even if it is currently empty** or you only intend to add strings. Static type, not runtime data, determines call compatibility.

Why does Java not automatically treat `List<String>` as `List<Object>`? If allowed, code receiving `List<Object>` could add an `Integer` to a list the caller trusts to contain only `String`, breaking type safety.

If an API only needs to **read** elements as `Object`, it can accept an appropriate `List<?>` or `List<? extends SomeBase>` parameter. That is an API design choice, not a reason to turn every collection in a project into `List<Object>`. With `List<?>`, arbitrary non-null elements cannot be added because the actual element type is unknown.

## 5. Ways to Preserve the Right Type for Empty Collections

### 5.1. Approach 1 — Explicit left-hand declaration

~~~java
List<String> names = new ArrayList<>();
Set<Integer> ids = new HashSet<>();
Map<String, Integer> counters = new HashMap<>();
~~~

This is usually the simplest choice for an empty collection created to have elements added in subsequent statements. The left-hand side both expresses the **type contract** and supplies inference context for diamond.

### 5.2. Approach 2 — Use `var` while writing the type argument in the constructor

~~~java
var names = new ArrayList<String>();       // ArrayList<String>
var ids = new HashSet<Integer>();          // HashSet<Integer>
var counters = new HashMap<String, Integer>(); // HashMap<String,Integer>
~~~

There is no "type loss" here: `var` infers from the `new ArrayList<String>()` expression that already has a concrete type argument. Choose this approach when the implementation type is what you genuinely want to use locally.

**Careful:** `var names = new ArrayList<String>();` has static type `ArrayList<String>`, while `List<String> names = new ArrayList<>();` has declared type `List<String>`. Both can hold the same object and both enforce `String` elements, yet the set of methods visible on the variable differs.

### 5.3. Approach 3 — Type witness for generic factories

The `<T>` placed **before the method name** after the dot is the way to explicitly write type arguments for a generic method:

~~~java
var names = List.<String>of();                   // List<String>
var cached = Collections.<String>emptyList();    // List<String>
var ids = Set.<Integer>of();                     // Set<Integer>
var mapping = Map.<String, Integer>of();         // Map<String,Integer>
var stream = Stream.<String>empty();             // Stream<String>
var optional = Optional.<String>empty();         // Optional<String>
~~~

Use this when you want `var` and an empty factory while still retaining a concrete type. The `<>` of diamond in `new ArrayList<>()` and the `<String>` type witness in `List.<String>of()` serve different roles: diamond **asks the compiler to infer the type argument**, whereas a type witness **supplies the type argument directly**.

Do not confuse `List.<String>of()` with `List<String>.of()`: the second is not valid static generic method invocation syntax.

### 5.4. Approach 4 — Pass a typed collection or argument

~~~java
var names = new ArrayList<>(List.of("An", "Binh")); // ArrayList<String>
var emptyNames = new ArrayList<>(List.<String>of()); // ArrayList<String>
~~~

In the first case, the `String` elements constrain the type. In the second case, the list **is still empty**, yet the argument's generic type was explicitly defined with a type witness; thus the compiler can infer `ArrayList<String>`.

An intermediate variable can be used:

~~~java
List<String> seed = List.of();
var names = new ArrayList<>(seed); // ArrayList<String>
~~~

The number of elements in `seed` does not matter for inference here; `Collection<? extends String>` is type information available from the `seed` variable.

### 5.5. Approach 5 — Receive the result from a method with an explicit return type

~~~java
static List<String> loadNames() {
    return List.of();
}

// In another method:
var names = loadNames(); // List<String>, even though loadNames() returns an empty list
~~~

`loadNames()` is declared to return `List<String>`; the compiler knows the return type from the **method signature**, without needing to see how many elements exist at runtime. This is an important pattern when fetching data through repositories/services/APIs.

### 5.6. Capacity, length, and variable names do not determine `T`

~~~java
var a = new ArrayList<>(0);        // ArrayList<Object>
var b = new ArrayList<String>(0);  // ArrayList<String>
var c = new String[0];             // String[]
~~~

The argument `0` in `new ArrayList<>(0)` only specifies the **initial capacity** for `ArrayList`, not the element type; therefore it does not supply `T`. With the array `new String[0]`, the component type `String` is written directly in the array creation expression, so `var` infers `String[]` even though the length is 0. A variable name like `stringList` cannot force the compiler to choose `String` either.

## 6. Common Empty Generic Factories

### 6.1. `List.of()` and `Collections.emptyList()`

~~~java
var a = List.of();                  // List<Object>
var b = Collections.emptyList();    // List<Object>
var c = List.<String>of();          // List<String>
var d = Collections.<String>emptyList(); // List<String>
~~~

Both `List.of()` and `Collections.emptyList()` return lists whose structure cannot be modified via the list API. The focus of this lesson is **generic type inference**: `a` and `b` lack type arguments, while `c`/`d` have type `String` thanks to type witnesses. Writing `List<String> a = List.of();` is also enough for the compiler to infer `String` without a type witness.

### 6.2. `Set.of()`

~~~java
var empty = Set.of();               // Set<Object>
var names = Set.<String>of();       // Set<String>
Set<String> target = Set.of();      // Set<String>
~~~

`Set.of` rejects `null` elements and makes no iteration order guarantee. For an empty set, these properties do not change the generic issue: without a target type, parameter `E` typically infers `Object`.

### 6.3. `Map.of()` and `new HashMap<>()`

~~~java
var emptyMap = Map.of();                    // Map<Object,Object>
var typedMap = Map.<String, Integer>of();   // Map<String,Integer>
Map<String, Integer> target = Map.of();     // Map<String,Integer>

var mutableMap = new HashMap<>();              // HashMap<Object,Object>
var mutableTyped = new HashMap<String,Integer>(); // HashMap<String,Integer>
~~~

`Map` requires **two** type arguments: `K` for keys and `V` for values. Keep both types accurate according to the contract, especially when passing to a method requiring `Map<String,Integer>`. With `var mutableMap = new HashMap<>()`, adding a `("A", 1)` entry later **does not change** the `Object,Object` generic types.

### 6.4. `Optional.empty()`

~~~java
var unknown = Optional.empty();           // Optional<Object>
var known = Optional.<String>empty();     // Optional<String>
Optional<String> expected = Optional.empty(); // Optional<String>
~~~

`Optional` is not a collection, yet it is a very similar empty generic factory example. With no inner value to constrain `T`, target types and type witnesses are especially useful. In APIs, publish a signature returning `Optional<User>` instead of letting callers guess from runtime data.

### 6.5. `Stream.empty()` and empty pipelines

~~~java
var stream = Stream.empty();                    // Stream<Object>
var typedStream = Stream.<String>empty();       // Stream<String>
var values = Stream.<String>empty().toList();   // List<String>
~~~

`Stream.toList()` was introduced in Java 16 and thus works in Java 17+ examples. An empty stream carries no elements on its own to constrain `T`; specifying the type in `Stream.<String>empty()` allows subsequent operations to accept `String`. The result of `toList()` is an unmodifiable list under the modern Java contract.

### 6.6. Empty collection does not mean it always falls back to `Object`

~~~java
enum Level { LOW, HIGH }
var levels = EnumSet.noneOf(Level.class); // EnumSet<Level>
var names = new String[0];                // String[]
~~~

`EnumSet.noneOf(Level.class)` takes a class token carrying sufficient enum type information, so it returns `EnumSet<Level>` despite the set being empty. `new String[0]` has an explicit component type. With a generic method whose type parameter bound is other than `Object`, the compiler can also infer that bound instead of `Object` when other constraints are absent. Hence, do not mechanically state that "every empty collection under `var` has type `Object`".

## 7. Type Inference Does Not Depend on Future `add` Operations

Example:

~~~java
var users = new ArrayList<>(); // ArrayList<Object>
users.add("An");               // OK
users.add("Binh");             // OK
// users is still ArrayList<Object> now
~~~

Even though there are two elements that are both `String`, the generic type was finalized at **declaration** time. If later there is:

~~~java
void sendNames(List<String> names) {
    // process names
}
~~~

then `sendNames(users)` **does not compile**, because `ArrayList<Object>` cannot be converted to `List<String>`. Saying "the list currently contains only Strings" cannot substitute for the type contract. To fix it, replace the declaration statement from the start with `List<String> users = new ArrayList<>();` or `var users = new ArrayList<String>();`.

Do not use an unchecked cast `(List<String>) (List<?>) users` just to get past the compiler either. Such casts can hide incompatible data and lead to errors when elements are read as `String`. Fix the type design properly or convert elements with actual checks if handling untrusted data sources.

## 8. Empty, Unmodifiable, and Generic Type Are Three Distinct Concepts

| Example | Reference type per declaration | Can add elements via list? | Initially empty? |
| --- | --- | --- | --- |
| `var a = new ArrayList<>();` | `ArrayList<Object>` | Yes | Yes |
| `var a = new ArrayList<String>();` | `ArrayList<String>` | Yes | Yes |
| `var a = List.of();` | `List<Object>` | No | Yes |
| `var a = List.<String>of();` | `List<String>` | No | Yes |
| `List<String> a = new ArrayList<>();` | `List<String>` | Yes, if instance is mutable | Yes |
| `List<String> a = Collections.emptyList();` | `List<String>` | No | Yes |

`var a = List.of();` has type `List<Object>`, yet that **does not** mean `a.add("x")` succeeds: the `add` call can pass compile-time type checking (`String` is `Object`) but will throw `UnsupportedOperationException` at runtime because the list cannot be modified.

Conversely, `var a = new ArrayList<String>();` has the exact generic type `String` and allows adding/removing elements because `ArrayList` is mutable. **Generic type** controls element types, whereas **mutability** is governed by the implementation/API contract.

A collection with the right generic type is not necessarily deeply immutable either: `List<MutableUser>` can be an unmodifiable list while still holding `MutableUser` objects whose state can be modified. Do not confuse this issue with type inference.

## 9. Complete Example, Compilable/Runnable on Java 17+

Save the following code into **`EmptyCollectionsInference.java`**. The program uses type-checking assignments (`List<Object>`, `List<String>`, `Map<String,Integer>`) so the compiler confirms the inference; calls to `acceptStrings` only accept lists of `String` elements.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Stream;

public class EmptyCollectionsInference {
    enum Level { LOW, HIGH }

    static List<String> readNothing() {
        return List.of();
    }

    static void acceptStrings(List<String> words) {
        System.out.println("acceptedStrings=" + words.size());
    }

    public static void main(String[] args) {
        var mixed = new ArrayList<>();
        List<Object> checkedMixed = mixed;
        mixed.add("Java");
        mixed.add(10);
        System.out.println("mixed=" + checkedMixed);

        var emptyFactory = List.of();
        List<Object> checkedFactory = emptyFactory;
        System.out.println("emptyFactory=" + checkedFactory.size());

        var typed = new ArrayList<String>();
        typed.add("typed");
        acceptStrings(typed);

        List<String> target = new ArrayList<>();
        target.add("target");
        System.out.println("target=" + target);

        var typedEmpty = List.<String>of();
        acceptStrings(typedEmpty);
        var typedFromCollections = Collections.<String>emptyList();
        acceptStrings(typedFromCollections);

        var seeded = new ArrayList<>(List.of("alpha", "beta"));
        acceptStrings(seeded);
        System.out.println("seeded=" + seeded);

        var blankSeed = new ArrayList<>(List.<String>of());
        blankSeed.add("later");
        acceptStrings(blankSeed);
        System.out.println("blankSeed=" + blankSeed);

        var fromMethod = readNothing();
        acceptStrings(fromMethod);

        var capacityZero = new ArrayList<Integer>(0);
        capacityZero.add(42);
        System.out.println("capacityZero=" + capacityZero);

        var mixedMap = new HashMap<>();
        Map<Object, Object> checkedMap = mixedMap;
        checkedMap.put("one", 1);
        checkedMap.put(2, "two");
        System.out.println("mixedMapSize=" + mixedMap.size());

        var typedMap = Map.<String, Integer>of();
        Map<String, Integer> checkedTypedMap = typedMap;
        System.out.println("typedMapSize=" + checkedTypedMap.size());

        var emptySet = Set.of();
        Set<Object> checkedEmptySet = emptySet;
        System.out.println("emptySetSize=" + checkedEmptySet.size());

        var none = Optional.<String>empty();
        var unknown = Optional.empty();
        Optional<String> checkedNone = none;
        Optional<Object> checkedUnknown = unknown;
        System.out.println("optionalsEmpty=" +
                (checkedNone.isEmpty() && checkedUnknown.isEmpty()));

        var streamResult = Stream.<String>empty().toList();
        acceptStrings(streamResult);

        var array = new String[0];
        String[] typedArray = array;
        System.out.println("arrayLength=" + typedArray.length);

        var enumSet = EnumSet.noneOf(Level.class);
        EnumSet<Level> checkedEnumSet = enumSet;
        System.out.println("enumSetSize=" + checkedEnumSet.size());
    }
}
~~~

Compile and run in the folder containing the file:

~~~bash
javac --release 17 EmptyCollectionsInference.java
java EmptyCollectionsInference
~~~

**Exact stdout** when running the program:

~~~text
mixed=[Java, 10]
emptyFactory=0
acceptedStrings=1
target=[target]
acceptedStrings=0
acceptedStrings=0
acceptedStrings=2
seeded=[alpha, beta]
acceptedStrings=1
blankSeed=[later]
acceptedStrings=0
capacityZero=[42]
mixedMapSize=2
typedMapSize=0
emptySetSize=0
optionalsEmpty=true
acceptedStrings=0
arrayLength=0
enumSetSize=0
~~~

Points to observe:

- `mixed` was inferred as `ArrayList<Object>`, so both `String` and `Integer` elements are added; the assignment `List<Object> checkedMixed = mixed` compiles.
- `emptyFactory` is verified to be `List<Object>` via the explicitly typed assignment, even though it has no elements.
- `typed`, `typedEmpty`, `typedFromCollections`, `seeded`, `blankSeed`, and `fromMethod` all pass through `acceptStrings(List<String>)` without compile errors. These cases have a clear source of type information.
- `blankSeed` illustrates an **empty** source collection that was explicitly typed as `String` via a type witness, allowing the constructor to infer `ArrayList<String>`.
- `capacityZero` has type `ArrayList<Integer>` because the constructor explicitly writes `Integer`, not because the capacity is 0.
- `mixedMap` is `HashMap<Object,Object>`; `Map.<String,Integer>of()` returns a `Map` with defined key/value types even when empty.
- `Optional.<String>empty()` and `Optional.empty()` differ in their type argument even though neither holds a value.
- `Stream.<String>empty().toList()` produces an unmodifiable `List<String>`; `EnumSet.noneOf(Level.class)` and `new String[0]` also preserve concrete types despite having no elements.

The `checked...` variables and the `acceptStrings` method are **compile-time verifications**, not using reflection to assert type parameters at runtime since Java generics undergo type erasure.

## 10. Compile Error Examples: Clearly Noted to Avoid Misapplication

The following snippets are **illustrations with erroneous lines**, not standalone runnable programs. Erroneous lines are commented out, and the explanations describe what happens if uncommented.

### 10.1. Assuming `List<Object>` is treated like `List<String>`

~~~java
var names = new ArrayList<>();         // ArrayList<Object>
// List<String> typedNames = names;    // ERROR: incompatible types
List<Object> typedObjects = names;     // OK
~~~

There is no implicit conversion from `List<Object>` to `List<String>` because generics are invariant.

### 10.2. Assuming added elements change the generic type

~~~java
var names = new ArrayList<>(); // ArrayList<Object>
names.add("An");
// acceptStrings(names);       // ERROR if acceptStrings requires List<String>
~~~

Even though `names` currently contains only a `String` element, its type is still `ArrayList<Object>`.

### 10.3. Assuming an unmodifiable factory allows adding elements

~~~java
var names = List.<String>of(); // List<String>
// names.add("An");            // COMPILES, yet throws UnsupportedOperationException at runtime
~~~

Having the right generic type does not make the list mutable.

### 10.4. Assuming diamond and raw type are equivalent

~~~java
var safe = new ArrayList<>(); // ArrayList<Object>, still has generic checking
var raw = new ArrayList();    // raw ArrayList, omits type argument
~~~

A raw type can create unchecked calls when converted to a parameterized type. In new code, only use types with explicit type arguments and avoid raw collections.

### 10.5. Assuming `var` guesses the type from the variable name or later methods

~~~java
var stringList = new ArrayList<>(); // still ArrayList<Object>
// saveStrings(stringList);          // error if saveStrings takes List<String>
~~~

The name `stringList` is not used by Java as an input to type inference. You must write `List<String> stringList = new ArrayList<>();` or `var stringList = new ArrayList<String>();`.

## 11. Applying This in API Design and Everyday Work

### 11.1. Creating a list to collect results

When the element type to be stored is clearly known, prefer:

~~~java
List<String> errors = new ArrayList<>();
for (var errorCode : List.of("E01", "E02")) {
    errors.add(errorCode);
}
~~~

Or if local scope truly needs the implementation type:

~~~java
var errors = new ArrayList<String>();
~~~

Avoid `var errors = new ArrayList<>();` if you want to guarantee that an `Integer` cannot be added by mistake or passed wrongly to an API expecting `List<String>`.

### 11.2. Returning an empty result from a service/repository

The API should declare the contract:

~~~java
public List<String> findNames() {
    return List.of(); // target type of return is List<String>
}
~~~

Caller:

~~~java
var names = findNames(); // List<String>, even when the result is currently empty
~~~

This is where `var` is very reasonable: the method signature shows the concrete type, and the caller does not need to repeat `List<String>`. Keep generic types exact at module boundaries; avoid returning raw `List` or `List<Object>` when the domain is genuinely `String`.

### 11.3. Initializing empty constants or default values

~~~java
private static final List<String> EMPTY_TAGS = List.of();
private static final Map<String, Integer> EMPTY_COUNTS = Map.of();
~~~

For fields, use explicit type declarations because Java **does not support** `var` for field types. Use immutable factories to supply default values; when a mutable collection is needed, create `new ArrayList<>()` with a clear target type.

### 11.4. Choosing a type to hold heterogeneous data

`List<Object>` has valid uses, such as a dataset genuinely holding mixed element types where the API handles type discrimination. However, do not accidentally get `Object` merely because an empty declaration lacks information:

~~~java
List<Object> mixedValues = new ArrayList<>(); // intentionally declared mixed
List<String> userNames = new ArrayList<>();   // intentionally declared user names
~~~

Using `var` with empty factories without checking the type often surfaces problems later during API integration, which are harder to diagnose than stating the contract clearly at the declaration point.

### 11.5. Controlling mutability independently from type inference

Choose the structure suited to the goal:

- `List<String> collected = new ArrayList<>();`: a list that can be appended to.
- `List<String> empty = List.of();`: an unmodifiable empty list.
- `List<String> snapshot = List.copyOf(collected);`: creates an unmodifiable list preserving the structure at copy time from a mutable source.
- `var snapshot = List.copyOf(collected);`: also has type `List<String>` because `collected` already carries the `String` type parameter.

Note that `List.copyOf` does not create a deep copy of mutable elements; this is an immutability design concern and does not alter the `String` inference in the example above.

### 11.6. Specifying types for streams/Optionals upfront when empty

~~~java
var noUsers = Optional.<String>empty();
var noEvents = Stream.<String>empty().toList();
~~~

When needing to pass the result into an API accepting `Optional<String>`/`List<String>`, a type witness guarantees the right generic type. If there is already a method signature returning those types, target typing in `return Optional.empty();` or `return List.of();` also works.

## 12. Quick Checklist Before Reviewing a Pull Request

| Situation | Recommended Choice | Reason |
| --- | --- | --- |
| Local empty collection to add `String`s | `List<String> xs = new ArrayList<>();` | Clear target type, prevents adding wrong kinds |
| Want `var` and mutable `ArrayList<String>` | `var xs = new ArrayList<String>();` | Constructor supplies `T` |
| Want `var` and empty unmodifiable `List<String>` | `var xs = List.<String>of();` | Factory has type witness |
| Have a `Collection<String>` source, making a mutable copy | `var xs = new ArrayList<>(source);` | Constructor receives full type from source |
| Getting `List<String>` from a method | `var xs = loadNames();` | Method return type decides |
| Empty `Map` with `String` key / `Integer` value | `Map<String,Integer> map = new HashMap<>();` | Both key and value are constrained |
| Empty `Set<String>` | `Set<String> tags = Set.of();` | Target type and unmodifiability are clear |
| Empty `Optional<String>` | `Optional<String> value = Optional.empty();` | Target type defines the generic parameter |
| Zero-length array of `String` | `var xs = new String[0];` | Component type is explicitly written |
| Empty due to capacity = 0 | `var xs = new ArrayList<String>(0);` | Capacity does not aid generic inference |
| Truly need to hold multiple object types | `List<Object> xs = new ArrayList<>();` | Shows intent, avoids accidental broad inference |

## 13. Self-Check Exercises and Answers

**Exercise 1.** What type does `var numbers = new ArrayList<>();` have? Does adding `numbers.add(10)` turn it into `ArrayList<Integer>`?

**Answer:** `ArrayList<Object>`. `add` does not change the type parameter; it is an operation on the object after the compiler has finalized the variable's type.

**Exercise 2.** Why is `List<String> labels = List.of();` valid, yet `var labels = List.of();` does not infer `String`?

**Answer:** The first declaration has target type `List<String>`; the `var` declaration provides no target type, and the empty factory lacks elements to constrain `T`, usually choosing `Object`.

**Exercise 3.** What type does `var labels = List.<String>of();` have? Will `labels.add("A")` succeed?

**Answer:** `List<String>`. The `add` call can pass type checking, yet at runtime it throws `UnsupportedOperationException` because the list does not allow structural modification.

**Exercise 4.** What type does `var labels = new ArrayList<>(List.of("A", "B"));` have?

**Answer:** `ArrayList<String>`. The string elements in the constructor argument provide information to infer `T`.

**Exercise 5.** Can `var labels = new ArrayList<>(List.<String>of());` have `String`s added to it?

**Answer:** Yes. The empty `List` argument was already tagged with `String`, so the constructor infers `ArrayList<String>`, which is a mutable `ArrayList`.

**Exercise 6.** What type does `var ids = new ArrayList<>(0);` have? Does the `0` indicate the element type is `Integer`?

**Answer:** `ArrayList<Object>`. `0` is the initial capacity parameter, not an element or a type parameter.

**Exercise 7.** How do `var flags = Set.of();` and `var flags2 = Set.<String>of();` differ?

**Answer:** `flags`: `Set<Object>`; `flags2`: `Set<String>`. Both are empty and unmodifiable.

**Exercise 8.** What type does `var counters = new HashMap<>();` have, and how do you fix it if an API needs `Map<String,Integer>`?

**Answer:** `HashMap<Object,Object>`. Declare `Map<String,Integer> counters = new HashMap<>();` or `var counters = new HashMap<String,Integer>();`.

**Exercise 9.** What type does `var names = readNothing();` have if method `readNothing()` is declared to return `List<String>` and returns `List.of()`?

**Answer:** `List<String>`. The caller uses the return type in the method signature; inside the method body, `return List.of();` has target type `List<String>`.

**Exercise 10.** Does `var names = new String[0];` have type `Object[]` or `String[]`?

**Answer:** `String[]`, because the array creation expression explicitly specifies the `String` component type. Zero length does not erase that information.

**Exercise 11.** Do `var none = Optional.empty();` and `var noneString = Optional.<String>empty();` differ in value?

**Answer:** Both are empty `Optional`s, yet their inferred types are `Optional<Object>` and `Optional<String>`, respectively. The difference shows up when interacting with APIs requiring specific type parameters.

**Exercise 12.** Why cannot `var mixed = new ArrayList<>(); mixed.add("A");` be safely passed to `method(List<String>)`?

**Answer:** Because `mixed` is still `ArrayList<Object>`. Java does not allow implicit conversion to `List<String>`, even though the current runtime data only contains `String`; generic types are checked at compile time.

**Exercise 13.** `EnumSet.noneOf(Level.class)` returns an empty set; does `var levels = ...` infer `EnumSet<Object>`?

**Answer:** No. The method takes `Level.class` as type information, so the result is `EnumSet<Level>`. This is an important counterexample to generalizing "empty collections always infer Object".

**Exercise 14.** Which two lines clearly express the intent to create an empty mutable `List<String>`?

~~~java
var a = new ArrayList<>();
List<String> b = new ArrayList<>();
var c = new ArrayList<String>();
~~~

**Answer:** `b` and `c`. `a` is `ArrayList<Object>` due to having neither a target type nor arguments constraining `String`.

## 14. Official References

1. [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): explains `var` and the principle that the initializer is typed as a standalone expression.
2. [OpenJDK – Style Guidelines for Local Variable Type Inference](https://openjdk.org/projects/amber/guides/lvti-style-guide): recommends avoiding combining `var` with diamond/generic factories when type info is missing, such as `new ArrayList<>()` and `List.of()`.
3. [Dev.java – Type Inference](https://dev.java/learn/generics/type-inference/): target types, diamond, generic methods, and type witnesses.
4. [Java Language Specification – Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): declaration and type inference rules for local variables.
5. [Java Language Specification – Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): inference rules, type constraints, and contexts for generic methods/constructors.
6. [Java SE API – List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): `List.of`, `List.copyOf`, and unmodifiable rules.
7. [Java SE API – Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `Collections.emptyList` and collection utilities.
8. [Java SE API – Optional](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): `Optional.empty` and `Optional` operations.

**Key takeaway:** An empty collection does not automatically lose its generic type. What causes an overly broad type is usually **insufficient information in the initializer expression and the absence of a target type when using `var`**. Write `T` explicitly wherever possible (declaration, constructor, type witness, method signature, or typed arguments) so APIs and the compiler continue to enforce exact data types.
