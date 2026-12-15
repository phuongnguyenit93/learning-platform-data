# `Map.copyOf`: Generic Signature of Keys, Values, and the Source Map (Java 10+)

## 1. Overview

`Map.copyOf` is a static method added in **Java 10**, located in the `java.util.Map` interface. It takes a source map and returns a map that is **unmodifiable through the Map API** (*unmodifiable map*) containing the key–value mappings at the time of copying.

Example:

```java
Map<String, Integer> source = Map.of("A", 10, "B", 20);
var copied = Map.copyOf(source);
```

The two statements above assume `import java.util.Map;` and are placed inside a method. `copied` has the **static type `Map<String, Integer>`**. The compiler still checks the exact `String` key type and `Integer` value type, even when `var` is used.

The most important point of this lesson is not how to call `copyOf`, but its **generic signature with two type parameters `K`, `V` and two wildcards on the source argument**. Because of this, Java can produce a result with wider key/value types than the source without requiring an unsafe cast.

## 2. Official Signature of `Map.copyOf`

```java
static <K, V> Map<K, V> copyOf(Map<? extends K, ? extends V> map)
```

This is an API signature, not a definition you need to rewrite yourself.

| Component | Meaning |
| --- | --- |
| `static` | Called via `Map.copyOf(...)`, without needing a `Map` instance to invoke it on. |
| `<K, V>` | Two type parameters of the **generic method** itself. `K` is the key type and `V` is the value type chosen for the call. |
| `Map<K, V>` | Return static type: a Map with keys of type `K` and values of type `V`. |
| `Map<? extends K, ? extends V>` | Source Map whose key type is some subtype of `K` and whose value type is some subtype of `V`. |
| `map` | Source argument containing the mappings to copy. |

A few equivalent ways to express this:

- `? extends K`: source keys read out can be used as type `K`.
- `? extends V`: source values read out can be used as type `V`.
- The two type parameters are **inferred independently**. If keys are `String` and values are `Integer`, you can choose `K=String, V=Integer` or a suitable supertype pair such as `K=CharSequence, V=Number`, depending on **the context of the call**.
- `K` and `V` must be reference types in Java generics, such as `Integer`, not the primitive `int`.

Do not mistake `Map<? extends K, ? extends V>` for a type of "Map that can change keys and values on its own". This is a **compile-time constraint** on existing objects.

### Illustration of the inference flow

```text
Source Map: Map<String, Integer>
                  |
                  v
copyOf(Map<? extends K, ? extends V>)
            String <: K
            Integer <: V
                  |
                  v
Choose K and V based on source type and target type (if present)
                  |
                  v
Result: Map<K, V>
                  |
                  v
The var variable receives the inferred result type
```

The notation `<:` means "is a subtype of". In the example, `String` is a subtype of `CharSequence` and `Integer` is a subtype of `Number`.

## 3. Why are two `extends` wildcards needed?

### 3.1. Java generics are invariant

`String` implements `CharSequence`, and `Integer` extends `Number`. However, that does **not** make `Map<String, Integer>` a subtype of `Map<CharSequence, Number>`:

```java
Map<String, Integer> scores = Map.of("An", 10);
// Map<CharSequence, Number> direct = scores; // Compile error.
```

Reason: if such a direct assignment were allowed on a modifiable map, the variable `direct` could accept a `StringBuilder` key and a `Double` value, breaking the constraint that `scores` declares. Therefore, Java does not allow that direct type argument widening.

### 3.2. `Map.copyOf` accepts a narrower source thanks to wildcards

```java
Map<String, Integer> scores = Map.of("An", 10);

Map<CharSequence, Number> widened = Map.copyOf(scores);
```

This is **valid Java**. When calling the method, the compiler chooses `K=CharSequence` and `V=Number` from the target type. The source `Map<String,Integer>` matches the parameter `Map<? extends CharSequence, ? extends Number>`.

The returned result has static type `Map<CharSequence,Number>`, while the key `"An"` is still a `String` object and the value `10` is still an `Integer`. **There is no step that converts objects to another class** when "widening" type arguments.

### 3.3. Each side can be widened independently

```java
Map<String, Integer> scores = Map.of("An", 10);

Map<CharSequence, Integer> widerKey = Map.copyOf(scores);
Map<String, Number> widerValue = Map.copyOf(scores);
Map<Object, Object> widerBoth = Map.copyOf(scores);
```

All three compile. The source argument constraint requires **source keys compatible with `K`** and **source values compatible with `V`**; it is not required to widen both sides at the same time.

Why not use `? super K`, `? super V`? Because `Map.copyOf` **reads data from the source to build the result**. A Map containing supertype keys/values does not allow concluding that all of those keys/values are subtypes `K`/`V`. The PECS (*Producer Extends, Consumer Super*) principle helps remember the appropriate wildcard direction: the source is producing data, hence `extends`.

## 4. `var` and an explicit target type can lead to different results

### 4.1. `var` takes its type from the right-hand expression

```java
Map<String, Integer> scores = Map.of("An", 10);
var inferred = Map.copyOf(scores); // Map<String, Integer>
```

When there is no wider target type requirement, `K` and `V` are inferred from the known type arguments of the source; `var` receives the static type of the returned expression. `var` does not mean "untyped" and does not make the Map use a raw type.

### 4.2. The type on the left-hand side provides a *target type*

```java
Map<CharSequence, Number> widened = Map.copyOf(scores);
```

Here the left-hand side supplies type context for inferring the `copyOf` call. This is **different** from creating `var inferred` and then trying to assign it later:

```java
var inferred = Map.copyOf(scores);  // Map<String, Integer>
// Map<CharSequence, Number> invalid = inferred; // Invariance error.
```

The validity of `Map<CharSequence,Number> widened = Map.copyOf(scores)` comes from **type argument inference of the method call**, not from `Map<String,Integer>` being directly assignable to a wider Map.

### 4.3. Wanting to use `var` while choosing a wider type: *explicit type witness*

```java
var widened = Map.<CharSequence, Number>copyOf(scores);
// Static type: Map<CharSequence, Number>
```

The `<CharSequence, Number>` part right after `Map.` explicitly specifies `K` and `V` of the **generic method call**. This is not a cast and does not alter the key/value objects.

In real code, you can choose either approach:

```java
Map<CharSequence, Number> a = Map.copyOf(scores);
var b = Map.<CharSequence, Number>copyOf(scores);
```

Both have the same **static type** and unmodifiable contract. The first approach is often more readable when the result type is an important part of the API; the second is useful when you want to keep `var` while still explicitly deciding the type arguments.

## 5. Sources with wildcards: watch out for capture conversion

An advanced case that is often written incorrectly is:

```java
Map<String, ? extends Number> source = Map.of("A", 10);
var copy = Map.copyOf(source);
```

The source's value is declared as "an unknown subtype of `Number`", not necessarily `Number` itself. When inferring types from such a source, Java may use a **capture type**; in compiler messages it is described in the form `CAP#1 extends Number`.

Because of generic invariance, **you should not claim** that the `copy` variable in the `var` statement has become `Map<String,Number>`:

```java
Map<String, ? extends Number> source = Map.of("A", 10);
var copy = Map.copyOf(source);

// Map<String, Number> bad = copy;
// Error: the captured value type does not automatically become Number.
```

This error was verified with `javac --release 17`: the compiler reports that `Map<String,CAP#1>` cannot be assigned to `Map<String,Number>`.

**Correct fix: provide the target type at the call site itself:**

```java
Map<String, Number> widened = Map.copyOf(source);
```

or specify a type witness:

```java
var widened = Map.<String, Number>copyOf(source);
```

Both compile because the type of each source value is still a subtype of `Number`. Do not confuse them with an assignment after `var copy` has already locked in the capture type.

Wildcards can also appear on both sides:

```java
Map<? extends CharSequence, ? extends Number> source =
        Map.of("A", 10);

Map<CharSequence, Number> result = Map.copyOf(source);
```

This is a valid call, as long as the subtype constraints for keys and values are satisfied.

**Note:** an `extends` wildcard does not by itself turn the source into an immutable map. Although you cannot arbitrarily call `put` through a wildcard reference, the source object can still be modified through another reference if it is a mutable map.

## 6. Key–value inference of `Map.of` combined with `Map.copyOf`

With the `Map.of` factory:

```java
var source = Map.of("count", 10); // Map<String, Integer>
var copied = Map.copyOf(source);  // Map<String, Integer>
```

- `"count"` is a `String`, so `K` is normally inferred as `String`.
- The literal `10` is an `int`, boxed into `Integer` to serve as a generic value, so `V` is `Integer`.
- `Map.copyOf` receives a `Map<String,Integer>` input and continues inferring types for the result Map.

### The empty map case

```java
var empty = Map.copyOf(Map.of());
```

In this standalone context there are no keys/values or specific target type; the static type of `empty` is `Map<Object,Object>`.

If you need an empty map with specific generics:

```java
Map<String, Integer> empty1 = Map.copyOf(Map.of());
var empty2 = Map.<String, Integer>copyOf(Map.of());
```

Both are `Map<String,Integer>`. If there is no real source map, `Map.<String,Integer>of()` is also a concise option for creating an empty unmodifiable map.

Remember that `Map<String,int>` is **invalid**: Java generics accept **reference types** as type arguments, such as `Integer`, not primitive `int`.

## 7. Generic signature of a custom helper

The two-wildcard signature can be reused for an application API method:

```java
static <K, V> Map<K, V> snapshot(
        Map<? extends K, ? extends V> source) {
    return Map.copyOf(source);
}
```

This is a **method placed inside a class with `import java.util.Map`**, not a standalone program.

Usage:

```java
Map<String, Integer> scores = Map.of("A", 10);

var exact = snapshot(scores); // Map<String, Integer>
Map<CharSequence, Number> broad = snapshot(scores);
```

This helps design a general API: the method accepts a source map with a pair of type arguments that **may be narrower** than the output type pair. If exact key/value types need to be preserved, choose a narrow target type; if an external API needs `Map<CharSequence,Number>`, wider types can be inferred from the target type.

Keep two goals separate: **the type of data the API exposes** and **the actual objects stored by the Map**. Widening generic types through a helper does not clone, cast, or transform the objects inside.

## 8. How does an unmodifiable copy differ from the source map?

### 8.1. The result disallows `put` or `remove`

```java
Map<String, Integer> source = Map.of("A", 10);
Map<String, Integer> copied = Map.copyOf(source);

// copied.put("B", 20); // Compiles, throws
                         // UnsupportedOperationException at runtime.
```

The `Map<K,V>` signature **does not contain a generic marker saying the Map is immutable**. Rejecting mutator methods is the **runtime contract of `copyOf`**, distinct from compile-time generic type checking.

### 8.2. Structural copy vs. unmodifiable view

```java
var source = new java.util.HashMap<String, Integer>();
source.put("A", 10);

var copy = Map.copyOf(source);
var view = java.util.Collections.unmodifiableMap(source);

source.put("B", 20);

System.out.println(copy.size()); // 1
System.out.println(view.size()); // 2
```

`Map.copyOf` does not reflect adding mappings to the source **after the result is created**. By contrast, `Collections.unmodifiableMap` is a **view backed by the original map**: you cannot call `put` through the view, yet modifications made through `source` are still observed.

### 8.3. Does not deep-copy keys or values

`Map.copyOf` **does not clone** each key/value object. If a mutable value changes state through another reference, that change can still be seen through the result. For mutable keys, modifying properties involved in `equals`/`hashCode` can break key lookup. Prefer key types with stable state.

This is a matter of **object references and data modeling**, independent of generics `K`/`V` and the two `extends` wildcards.

### 8.4. Other contract limitations

- `Map.copyOf(null)` or a source containing `null` keys/values will throw `NullPointerException`.
- The result does not guarantee the **iteration order** of entries, keys, or values. Do not print the whole map to use as fixed test output across JDKs.
- The result is a **value-based instance**: it may reuse a source map that is already suitably unmodifiable; do not rely on `copy == source` or `copy != source`.
- Use `Map.equals` or `hashCode` for content comparison, not identity as a business contract or synchronization lock.
- `copyOf` does not create an **atomic snapshot** when an unsynchronized mutable source is being modified concurrently; synchronizing or managing source consistency is the caller's responsibility.
- Do not infer that the result has runtime class `HashMap` or a fixed internal class from the `Map<K,V>` return signature.

These limitations do not change the generic signature; they describe the **actual runtime behavior** of the object returned by the method.

## 9. Complete Java 17+ Program

Save the contents below into the file **`MapCopyGenericDemo.java`**:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public class MapCopyGenericDemo {
    static <K, V> Map<K, V> snapshot(
            Map<? extends K, ? extends V> source) {
        return Map.copyOf(source);
    }

    public static void main(String[] args) {
        Map<String, Integer> source = new HashMap<>();
        source.put("A", 10);
        source.put("B", 20);

        var inferred = Map.copyOf(source);
        Map<String, Integer> inferredProof = inferred;

        Map<CharSequence, Number> widened = Map.copyOf(source);

        var explicit = Map.<CharSequence, Number>copyOf(source);
        Map<CharSequence, Number> explicitProof = explicit;

        var throughMethod = snapshot(source);
        Map<String, Integer> methodProof = throughMethod;

        System.out.println("inferredA=" + inferred.get("A"));
        System.out.println("widenedB=" + widened.get("B"));
        System.out.println("explicitA=" + explicit.get("A"));
        System.out.println(
                "methodEquals=" + throughMethod.equals(inferred)
        );

        var view = Collections.unmodifiableMap(source);
        source.put("C", 30);
        System.out.println("copySize=" + inferred.size());
        System.out.println("viewSize=" + view.size());

        try {
            inferred.put("X", 99);
        } catch (UnsupportedOperationException expected) {
            System.out.println("putRejected=true");
        }

        try {
            Map.copyOf(Collections.singletonMap("x", null));
        } catch (NullPointerException expected) {
            System.out.println("nullRejected=true");
        }

        var empty = Map.copyOf(Map.of());
        Map<Object, Object> emptyProof = empty;
        System.out.println("emptySize=" + empty.size());
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 MapCopyGenericDemo.java
java MapCopyGenericDemo
```

**Exact stdout:**

```text
inferredA=10
widenedB=20
explicitA=10
methodEquals=true
copySize=2
viewSize=3
putRejected=true
nullRejected=true
emptySize=0
```

Point-by-point explanation:

1. The assignment lines `inferredProof`, `explicitProof`, `methodProof`, and `emptyProof` **verify static types at compile time**. If the inferred result were incompatible, `javac` would report an error before the program runs.
2. `inferred` has type `Map<String,Integer>`; `widened` and `explicit` are `Map<CharSequence,Number>`; yet data is looked up using the same keys `"A"`, `"B"`.
3. `throughMethod` is inferred through the generic helper and has equal content to `inferred`, so `methodEquals=true`.
4. `copySize=2` and `viewSize=3` show that `Map.copyOf` preserves a structural snapshot, whereas `Collections.unmodifiableMap` still tracks the source.
5. `putRejected=true` proves unmodifiability; `nullRejected=true` proves rejection of `null` values.
6. `emptySize=0` can be verified at runtime; the line `Map<Object,Object> emptyProof = empty;` exists only to **check generics at compile time**.

The code was compiled with `javac --release 17` and run on a current JDK. No preview features are needed.

## 10. Common Mistakes

**Mistake A — Confusing element subtype relationships with Map subtyping.**

```java
Map<String, Integer> source = Map.of("A", 10);
// Map<CharSequence, Number> bad = source; // Wrong.
Map<CharSequence, Number> good = Map.copyOf(source); // Right.
```

**Mistake B — Letting `var` infer first and then trying to assign to wider generics.**

```java
var copy = Map.copyOf(source); // Map<String,Integer>
// Map<CharSequence,Number> bad = copy; // Wrong.
var good = Map.<CharSequence,Number>copyOf(source); // Right.
```

**Mistake C — Ignoring wildcard capture on the source.**

```java
Map<String, ? extends Number> source = Map.of("A", 10);
var copy = Map.copyOf(source);
// Map<String,Number> bad = copy; // Wrong: capture type.
Map<String,Number> good = Map.copyOf(source); // Right.
```

The snippets above are **separate scenarios**, assuming imports are present and placed inside a method. Do not paste declarations with duplicate names `source`, `copy` verbatim into a single block.

**Mistake D — Using raw types or unchecked casts to force the return type.** Avoid `Map raw = ...` and unchecked casts; the wildcard signature lets you express most cases where the source is narrower than the target while still being compile-time checked.

**Mistake E — Thinking `Map.copyOf` returns a modifiable Map.** `put`/`remove` are rejected at runtime even if the arguments have the right generic types.

**Mistake F — Thinking wildcards clone objects or automatically ensure thread safety.** `? extends` only serves type compatibility; the result does not deep-copy keys/values and does not automatically synchronize iteration over a concurrently modified source.

## 11. Self-Check Exercises

**Question 1:** Why does the signature accept `Map<? extends K, ? extends V>` while returning `Map<K,V>`?  
**Answer:** To accept a map whose keys/values are subtypes of the result types `K,V`, allowing the method to copy data without requiring both pairs of type arguments to match identically.

**Question 2:** Is `Map<String,Integer> s = Map.of("A",1); Map<CharSequence,Number> x = Map.copyOf(s);` valid?  
**Answer:** Yes. The target type allows inferring `K=CharSequence` and `V=Number`; the source keys `String` and values `Integer` satisfy the wildcards.

**Question 3:** What type does `var x = Map.copyOf(Map.of());` have?  
**Answer:** In this context it is `Map<Object,Object>` because there are no specific arguments or target type for keys and values.

**Question 4:** After `var x = Map.copyOf(source)` with a source `Map<String, ? extends Number>`, why can `Map<String,Number> y=x;` be invalid?  
**Answer:** `var` can infer the wildcard's capture value type; generic invariance disallows assigning a Map with a capture subtype directly to `Map<String,Number>`. Use `Map<String,Number> y = Map.copyOf(source);` to get target typing directly at the call site.

**Question 5:** Does `Map.copyOf` convert an `Integer` into a new `Number` object when returning `Map<String,Number>`?  
**Answer:** No. Type widening is a static relationship, not an automatic conversion or deep copy of objects.

**Question 6:** Can the result be modified via `put` if `K,V` are valid?  
**Answer:** No. Generics check key/value types, while `Map.copyOf` guarantees an unmodifiable result; `put` will throw `UnsupportedOperationException`.

## 12. Key Takeaways

1. The exact signature is **`static <K,V> Map<K,V> copyOf(Map<? extends K,? extends V> map)`**.
2. `K` and `V` are the **key/value types of the result**; the `extends` wildcards allow the **source to have narrower types**.
3. Java generics are invariant: you cannot directly assign `Map<String,Integer>` to `Map<CharSequence,Number>`, but you can use **`Map.copyOf` with target typing**.
4. `var` infers the final type of the expression; to control the return type, use an explicit target declaration or a **type witness** `Map.<K,V>copyOf(...)`.
5. A source with wildcards can cause the result to use a **capture type**; do not equate a capture with its upper bound.
6. `Map.copyOf` returns an unmodifiable Map, does not accept `null`, does not guarantee iteration order or identity, does not deep-copy objects, and does not automatically ensure an atomic snapshot when the source is modified concurrently.

## Official References

- Java SE 26 API — `Map.copyOf`: signature, generic parameters, and guarantees of unmodifiable maps: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)
- Java SE 26 API — `Map.of`, `Map.ofEntries`, and rules on keys/values: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html
- Java Language Specification — Parameterized Types, Subtyping, Capture Conversion, Type Inference: https://docs.oracle.com/javase/specs/jls/se25/html/index.html
- Dev.java — Generics, Wildcards, and Type Inference: https://dev.java/learn/generics/
- Java SE 26 API — `Collections.unmodifiableMap`: source-backed view: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)
