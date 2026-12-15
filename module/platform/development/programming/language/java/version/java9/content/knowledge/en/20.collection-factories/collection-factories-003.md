# Creating a Map with `Map.of`, `Map.entry`, and `Map.ofEntries`

Since Java 9, the `Map` interface has provided static factory methods to create a map from a known set of key–value pairs: `Map.of`, `Map.entry`, and `Map.ofEntries`. This is a concise way to declare fixed data, configuration, or small lookup tables without creating a `HashMap` and calling `put` repeatedly.

Maps created with these factories are **unmodifiable**: the map structure cannot have mappings added, removed, or replaced after creation. They do not automatically make objects stored as values immutable; if a value is a mutable object, the internal state of that object can still change.

## 1. `Map.of` — creating a map from up to 10 key–value pairs

`Map.of` has overloads accepting from 0 to 10 key–value pairs. Each pair is passed in the order `key, value`:

```java
Map<String, Integer> priorities = Map.of(
    "critical", 1,
    "normal", 2,
    "low", 3
);
```

The generic types `K` and `V` are usually inferred by the compiler from the arguments and target type. The example above creates a `Map<String, Integer>` with three mappings.

An empty map can also be created using `Map.of()`:

```java
Map<String, Integer> empty = Map.of();
```

Because the `Map.of` overloads stop at 10 pairs, you cannot pass 11 or more pairs directly into a single `Map.of` call. When more pairs are needed, use `Map.ofEntries`.

## 2. `Map.entry` — creating an unmodifiable entry

`Map.entry(key, value)` creates an unmodifiable `Map.Entry<K, V>` object. This entry is useful when preparing pairs to pass into `Map.ofEntries`:

```java
Map.Entry<String, Integer> archived = Map.entry("archived", 3);
```

You can read `getKey()` and `getValue()` from the entry. Calling `setValue(...)` throws `UnsupportedOperationException`. `Map.entry` does not accept `null` for either the key or the value; doing so throws `NullPointerException`.

`Map.entry` only creates a single entry, not a map. To combine multiple entries into a map, use `Map.ofEntries`.

## 3. `Map.ofEntries` — creating a map from multiple entries

`Map.ofEntries` accepts a variable number of `Map.Entry` objects. This is the right choice when a map has more than 10 pairs or when entries have already been created:

```java
Map<String, Integer> states = Map.ofEntries(
    Map.entry("draft", 0),
    Map.entry("archived", 3),
    Map.entry("published", 4)
);
```

You can pass entries already stored in variables:

```java
Map.Entry<String, Integer> archived = Map.entry("archived", 3);

Map<String, Integer> states = Map.ofEntries(
    Map.entry("draft", 0),
    archived,
    Map.entry("published", 4)
);
```

There is no 10-pair limit like the `Map.of` overloads; entries are passed as varargs. Each element must be a valid `Map.Entry`. Passing a `null` entry, a `null` key, or a `null` value causes `NullPointerException`.

## 4. Comparing the Three Methods

| Method | Result | When to use? | Main limits and rules |
| --- | --- | --- | --- |
| `Map.of(...)` | An unmodifiable `Map<K, V>` | Have at most 10 key–value pairs and want concise inline syntax | Overloads from 0 to 10 pairs; disallows null and duplicate keys |
| `Map.entry(k, v)` | An unmodifiable `Map.Entry<K, V>` | Want to represent a key–value pair, typically to pass into `Map.ofEntries` | Only creates an entry, not a map; key and value cannot be null |
| `Map.ofEntries(...)` | An unmodifiable `Map<K, V>` | Have more than 10 pairs or already have individual entries | Accepts varargs entries; disallows null entries, null keys/values, and duplicate keys |

All three methods have been available since Java 9. They belong to `java.util.Map`, so there is no need to import a separate implementation class like `HashMap` to call the factories.

## 5. Important Rules When Creating a Map

### Keys must be distinct

A map cannot contain two mappings with keys that are equal according to `equals`. If `Map.of` or `Map.ofEntries` receives duplicate keys, the call throws `IllegalArgumentException` at map creation time.

```java
// Throws IllegalArgumentException because both String keys equal "mode".
Map<String, Integer> invalid = Map.of(
    "mode", 1,
    "mode", 2
);
```

This rule applies to both map factories. For custom key types, comparison depends on how the class implements `equals` and `hashCode`; keys considered equal cannot appear together in the created map.

### Does not accept `null`

`Map.of` and `Map.ofEntries` do not allow `null` keys or values. `Map.entry` also disallows null in both positions. These cases throw `NullPointerException`.

This differs from some map implementations like `HashMap`, which allow one null key and multiple null values. If input data may be null, validate and handle it before calling the factory.

### Map structure cannot be modified

Maps created with `Map.of` and `Map.ofEntries` do not support operations that alter mappings. Calls such as `put`, `remove`, `clear`, or `replace` throw `UnsupportedOperationException`.

```java
Map<String, Integer> codes = Map.of("OK", 200);
codes.put("CREATED", 201); // Throws UnsupportedOperationException
```

You also cannot use `Map.entry` to modify a created pair via `setValue`.

### Do not rely on iteration order

The API does not guarantee the iteration order of `keySet()`, `values()`, or `entrySet()` for these factory maps. The order shown in a `Map.of` or `Map.ofEntries` call is not a guaranteed traversal order.

If the program needs insertion order, use `LinkedHashMap`. If it needs key-sorted order, consider `TreeMap`. Those two options have their own ordering rules and can be updated as needed.

### Unmodifiable does not mean deeply immutable

The map prevents modifying mappings, but values held inside are not automatically copied or made immutable. For example, if a value is a `List`, the program can still modify that list via a reference to it.

Therefore, when true immutability is required, consider using both immutable keys and immutable values, or creating appropriate immutable copies for nested objects.

### Do not rely on the identity of factory maps

Maps created by these factories are value-based instances. Do not use `==`, `System.identityHashCode`, or `synchronized (map)` locks that rely on their object identity. Use `equals` to compare map contents and use a dedicated lock object if synchronization is required.

## 6. Complete Example Runnable on Java 9 or Later

This example uses all three APIs, reads data from the maps, and demonstrates invalid cases:

```java
import java.util.Map;

public class Main {
    public static void main(String[] args) {
        Map<String, Integer> priorities = Map.of(
            "critical", 1,
            "normal", 2
        );

        Map.Entry<String, Integer> archived = Map.entry("archived", 3);
        Map<String, Integer> states = Map.ofEntries(
            Map.entry("draft", 0),
            archived,
            Map.entry("published", 4)
        );

        System.out.println(priorities.get("normal"));
        System.out.println(states.get("archived"));
        System.out.println(states.size());

        try {
            states.put("new", 5);
        } catch (UnsupportedOperationException ex) {
            System.out.println("unmodifiable");
        }

        try {
            Map.of("duplicate", 1, "duplicate", 2);
        } catch (IllegalArgumentException ex) {
            System.out.println("duplicate rejected");
        }

        try {
            Map.entry("null-value", null);
        } catch (NullPointerException ex) {
            System.out.println("null rejected");
        }
    }
}
```

Save the code to `Main.java`, then compile and run:

```bash
javac --release 9 Main.java
java Main
```

Exact output:

```text
2
3
3
unmodifiable
duplicate rejected
null rejected
```

The example does not iterate through `entrySet()` to print the whole map because iteration order is not guaranteed by the API. Instead, the program accesses specific keys so the output is always deterministic.

## 7. When to Use Factories vs. a Mutable Map?

Use `Map.of` when the mapping set is small, fixed, and has at most 10 pairs. Use `Map.ofEntries` when creating a map from many entries or when there are more than 10 pairs. Use `Map.entry` when representing an unmodifiable pair to pass to `Map.ofEntries`.

If you need to add, remove, or update mappings at runtime, create a mutable map, for example:

```java
Map<String, Integer> counters = new java.util.HashMap<>();
counters.put("success", 0);
counters.put("failure", 0);
counters.merge("success", 1, Integer::sum);
```

There is no need to create a `HashMap` just to hold a few fixed values that never change afterward; in those cases, the `Map` factories usually express intent more clearly.

## 8. Common Mistakes

- Passing 11 pairs directly into `Map.of`: there is no matching overload; switch to `Map.ofEntries` and create each pair with `Map.entry`.
- Thinking `Map.entry` itself creates a map: this method only returns a `Map.Entry`.
- Passing a null key or value: the factory throws `NullPointerException`; validate data beforehand.
- Passing duplicate keys: `Map.of` and `Map.ofEntries` throw `IllegalArgumentException`; check key uniqueness before creation.
- Calling `put` or `remove` on a factory map: the operation throws `UnsupportedOperationException`; use `HashMap` or another mutable implementation if updates are needed.
- Relying on the print or iteration order of the map: the API does not guarantee order; use `LinkedHashMap` or `TreeMap` when order is a requirement.
- Assuming inner values are also immutable: the map only prevents changing mappings; value objects may still be mutable.
- Comparing factory maps with `==`: compare contents with `equals` rather than relying on instance identity.

## 9. Key Takeaways

1. `Map.of` creates a map from 0 to 10 key–value pairs.
2. `Map.entry` creates an unmodifiable entry, not a map.
3. `Map.ofEntries` creates a map from a variable number of entries and is suitable when there are more than 10 pairs.
4. All three APIs are available since Java 9; keys and values must not be null.
5. Factory maps reject duplicate keys and return an unmodifiable map.
6. Do not rely on iteration order or the identity of factory maps; if a mutable or ordered map is needed, choose an appropriate implementation.
