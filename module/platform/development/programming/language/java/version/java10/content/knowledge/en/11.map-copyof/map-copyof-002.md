# Rule Prohibiting `null` Keys and `null` Values in `Map.copyOf` (Java 10+)

## Objectives

`Map.copyOf` is a factory method added in **Java 10** and still used in modern Java versions. The method takes an existing `Map` and returns an **unmodifiable** `Map` containing the current mappings. One rule to remember is: **the result of `Map.copyOf` must not contain `null` keys or `null` values**.

This lesson helps you:

- Read the generic signature and input preconditions of `Map.copyOf`.
- Understand why a `HashMap` source may be valid yet `Map.copyOf(source)` still throws `NullPointerException`.
- Distinguish `null` in the **source**, **keys**, and **values**, including cases where the invalid entry sits deep inside the Map.
- Compare with `Map.of`, `Map.ofEntries`, `Map.entry`, and implementations with different `null` policies.
- Validate, report errors, or normalize data before copying without accidentally losing business information.
- Distinguish an unmodifiable snapshot from a deep copy, and write a standalone runnable Java 17+ example.

## 1. Signature and Contract of `Map.copyOf`

Signature of `java.util.Map.copyOf`:

~~~java
static <K, V> Map<K, V> copyOf(Map<? extends K, ? extends V> map)
~~~

**Explanation:**

- `static`: called via `Map.copyOf(source)`, not invoked on an instance `source.copyOf()`.
- `<K, V>`: generic type parameters of the **method**, corresponding to the key type and value type.
- `Map<K, V>`: return type; this is an unmodifiable Map.
- `Map<? extends K, ? extends V>`: accepts a source Map whose key/value types are compatible with `K`/`V`, including subtypes.
- `map`: the source argument must be **non-`null`**. Every entry of the source must have a **non-`null` key** and a **non-`null` value**.

Valid example:

~~~java
Map<String, Integer> scores = Map.of("An", 9, "Binh", 8);
Map<String, Integer> immutableScores = Map.copyOf(scores);
~~~

The result contains the same key/value pairs as the source and rejects structural modifications. If `scores` were replaced later with a modifiable Map, that does **not** cause the result Map to change. `Map.copyOf` does not promise to always create a new object; for a source that is already a suitable unmodifiable Map, the implementation may return the same instance.

## 2. All Three `null` Cases Are Rejected

The Java Collections Framework has Map types that allow `null`, but **`Map.copyOf` does not accept `null` in any of the following positions**:

| Input data | Example | Behavior |
| --- | --- | --- |
| The source Map itself is `null` | `Map.copyOf(null)` | Throws `NullPointerException` |
| A `null` key | Source contains mapping `null -> 10` | Throws `NullPointerException` |
| A `null` value | Source contains mapping `"An" -> null` | Throws `NullPointerException` |
| Both keys and values are non-`null` | Source contains `"An" -> 10` | Valid, assuming the source Map obeys its contract |

The rule applies **to every entry**, not only the first or last entry. Java does not automatically drop invalid entries, does not convert `null` to the string `"null"`, and does not create a partial Map containing only a subset of mappings and return successfully.

Illustrative example (assumed to be inside a method with `import java.util.HashMap` and `import java.util.Map`):

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("An", 9);
source.put(null, 7);       // HashMap allows one null key

// Map.copyOf(source);    // Throws NullPointerException

source.remove(null);
source.put("Binh", null);   // HashMap also allows null values

// Map.copyOf(source);    // Still throws NullPointerException
~~~

The `put` lines above are **not** a `HashMap` error; the error occurs when calling the `Map.copyOf` factory, due to the stricter contract of the **result Map**.

## 3. Why does `HashMap` accept `null` while `Map.copyOf` does not?

`Map` is an interface. Implementations and factories may impose different restrictions, provided they fit their contracts.

- `HashMap` allows one `null` key and allows `null` values for multiple keys.
- `LinkedHashMap` inherits `HashMap`'s policy of allowing `null`.
- Not every Map allows `null` (for example, `ConcurrentHashMap` prohibits both `null` keys and `null` values).
- `Map.copyOf`, `Map.of`, and `Map.ofEntries` produce unmodifiable results **and prohibit `null`**.

Therefore, **"the source is a valid Map" does not mean "the source is suitable for calling `Map.copyOf`"**. When writing a method that accepts `Map<K,V>` from outside, merely looking at the `Map<K,V>` signature does not prove the source will not contain `null`.

In addition, when a `HashMap` contains key `"An"` with value `null`, `get("An")` returns `null`; if key `"An"` is **absent**, `get("An")` also returns `null`. For Maps that allow `null`, use `containsKey("An")` when you need to distinguish **an entry holding a null value** from **no entry**.

## 4. How does `Map.copyOf` differ from `Map.of` and `Map.ofEntries`?

All three prohibit `null`, but **the inputs passed in differ**:

~~~java
var byValues = Map.of("An", 9, "Binh", 8);

var byEntries = Map.ofEntries(
        Map.entry("An", 9),
        Map.entry("Binh", 8)
);

var source = new HashMap<String, Integer>();
source.put("An", 9);
source.put("Binh", 8);
var byCopy = Map.copyOf(source);
~~~

- `Map.of(k, v, ...)`: passes key/value pairs directly; has overloads for up to ten pairs.
- `Map.ofEntries(entry...)`: passes `Map.Entry` instances, convenient when there are many pairs; `Map.entry(k,v)` also prohibits `null`.
- `Map.copyOf(source)`: passes **an existing Map**; no need to list each pair individually.

Deliberately failing examples:

~~~java
// Map.of(null, 1);            // NullPointerException: null key
// Map.of("An", null);         // NullPointerException: null value
// Map.entry("An", null);      // NullPointerException right when creating the entry
// Map.copyOf(sourceWithNull); // NullPointerException when copying from a source containing null
~~~

If you call `Map.ofEntries(Map.entry("An", null))`, the error already occurs at the **`Map.entry`** step, before `Map.ofEntries` processes the entry list. Do not assume that every error in a nested expression originates from the same method.

Another point: `Map.of`/`Map.ofEntries` throw `IllegalArgumentException` for **duplicate keys** among the listed arguments. Meanwhile, a valid `Map` used as the source for `Map.copyOf` already has **unique keys**, so there are no duplicate entries in the input for the factory to detect.

## 5. Complete Java 17+ Program

Save the following code into **`MapCopyOfNullDemo.java`**:

~~~java
import java.util.HashMap;
import java.util.Map;

public class MapCopyOfNullDemo {
    private static void tryCopy(String label, Map<String, Integer> source) {
        try {
            Map.copyOf(source);
            System.out.println(label + ": accepted");
        } catch (NullPointerException error) {
            System.out.println(label + ": NullPointerException");
        }
    }

    public static void main(String[] args) {
        var source = new HashMap<String, Integer>();
        source.put("An", 9);
        source.put("Binh", 8);

        var snapshot = Map.copyOf(source);
        source.put("Chi", 7);

        System.out.println("snapshot size: " + snapshot.size());
        System.out.println("snapshot An: " + snapshot.get("An"));
        System.out.println("snapshot has Chi: " + snapshot.containsKey("Chi"));

        var nullKey = new HashMap<String, Integer>();
        nullKey.put(null, 1);
        tryCopy("null key", nullKey);

        var nullValue = new HashMap<String, Integer>();
        nullValue.put("An", null);
        tryCopy("null value", nullValue);

        tryCopy("null source", null);

        try {
            Map.of("An", null);
        } catch (NullPointerException error) {
            System.out.println("Map.of null value: NullPointerException");
        }

        try {
            Map.entry("An", null);
        } catch (NullPointerException error) {
            System.out.println("Map.entry null value: NullPointerException");
        }

        try {
            snapshot.put("Duong", 10);
        } catch (UnsupportedOperationException error) {
            System.out.println("snapshot put: UnsupportedOperationException");
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac MapCopyOfNullDemo.java
java MapCopyOfNullDemo
~~~

Standard output:

~~~text
snapshot size: 2
snapshot An: 9
snapshot has Chi: false
null key: NullPointerException
null value: NullPointerException
null source: NullPointerException
Map.of null value: NullPointerException
Map.entry null value: NullPointerException
snapshot put: UnsupportedOperationException
~~~

**Analysis:**

1. `snapshot` is created from two valid mappings and has size 2; after `"Chi"` is added to the source, the copy still does not have this key.
2. The two `HashMap` instances containing a `null` key or `null` value are accepted by `HashMap`, but `Map.copyOf` throws `NullPointerException`.
3. Passing a `null` source itself into `Map.copyOf` also throws `NullPointerException`, even when there are no entries to iterate over.
4. `Map.of` and `Map.entry` reject `null` values directly inside their respective factories.
5. The Map returned by `copyOf` does not support `put`, so a modification attempt throws `UnsupportedOperationException`.

The example only prints `size`, `get`, and `containsKey`; it does not print the entire `Map` in iteration order, because `Map.copyOf` **makes no guarantee about iteration order**. Exception message text can vary across JDKs; the program only prints the exception class name for stable output.

## 6. How to Validate the Source Before Calling `Map.copyOf`

If data from a service or user may contain `null`, you must decide on the handling policy **before** creating an unmodifiable Map.

### 6.1. Strict policy: detect and fail fast

This is the right choice when `null` keys and values represent a data error:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class StrictCopy {
    public static <K, V> Map<K, V> checkedCopy(Map<K, V> source) {
        Objects.requireNonNull(source, "source");
        var checked = new HashMap<K, V>();

        for (var entry : source.entrySet()) {
            K key = Objects.requireNonNull(entry.getKey(), "null key");
            V value = Objects.requireNonNull(entry.getValue(), "null value");
            checked.put(key, value);
        }

        return Map.copyOf(checked);
    }
}
~~~

This is a **standalone class** (save as `StrictCopy.java` if you want to compile it separately), not an addition to `MapCopyOfNullDemo`.

This approach provides more meaningful error messages. However, `checked` is a temporary copy for validation; in a multithreaded application, if the source data may be modified concurrently, consistent access must be ensured throughout reading/copying. Ordinary collections like `HashMap` do not automatically provide an atomic snapshot under concurrent modification.

### 6.2. Intentional policy: filter out invalid data

Do this only when business rules allow discarding entries with missing data. The snippet below is inside a method, with `import java.util.HashMap` and `import java.util.Map`:

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("An", 9);
source.put("Binh", null);

Map<String, Integer> cleaned = new HashMap<>();
for (var entry : source.entrySet()) {
    if (entry.getKey() != null && entry.getValue() != null) {
        cleaned.put(entry.getKey(), entry.getValue());
    }
}

Map<String, Integer> result = Map.copyOf(cleaned);
~~~

After filtering, `result` does not contain the `"Binh"` entry. **That is a business-data transformation**, not automatic behavior of `Map.copyOf`. If `null` means "not entered yet" or "unknown", dropping the entry can lose information; an explicit decision is required.

### 6.3. When absent values must be represented

If distinguishing "key present with no value yet" from "key absent" is part of the contract, do not use `Map<String, Integer>` with `null` and expect `copyOf` to preserve it.

One option is to model absence with a **non-null** value type, such as `Optional<Integer>`, if it fits your API:

~~~java
Map<String, java.util.Optional<Integer>> values = Map.of(
        "An", java.util.Optional.of(9),
        "Binh", java.util.Optional.empty()
);

var snapshot = Map.copyOf(values);
~~~

Here the Map contains no `null` values; the `Optional.empty()` object is a **non-null** value meaning "no number". Do not treat `Optional` as a mandatory replacement in every data model; a dedicated status type or domain object is sometimes more suitable.

## 7. Generic types `K`, `V` do not make `null` disappear

Java generics ensure **static type compatibility**, yet for ordinary reference types, a `String` or `Integer` variable can still hold `null`.

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("An", null); // Valid for generics and accepted by HashMap
// Map.copyOf(source);   // Throws NullPointerException
~~~

The notation `Map<String, Integer>` does not automatically mean keys or values cannot be `null`. That must come from the **API contract**, data validation, or additional static analysis tools in the project.

Similarly, `var snapshot = Map.copyOf(source)` does not turn `null` into a more type-safe value. `var` only infers the type from the initializer expression; it does not change the runtime rules of `Map.copyOf`.

## 8. About snapshots and immutability

`Map.copyOf` produces an unmodifiable result and does not reflect later additions, removals, or mapping replacements in the source. However, the method **does not create a deep copy** of the objects used as keys or values.

Illustrative example inside a method:

~~~java
var item = new StringBuilder("old");
var source = new HashMap<String, StringBuilder>();
source.put("name", item);

var snapshot = Map.copyOf(source);
item.append("-new");

System.out.println(snapshot.get("name")); // old-new
~~~

The Map still has only the mapping `"name"` to the same `StringBuilder` object; that object's state is mutable. For **mutable keys** whose `equals` or `hashCode` depends on mutable fields, modifying a key can break Map lookup correctness; immutable keys should be preferred.

Additionally, `Map.copyOf` may reuse the same instance when the source is already a suitable unmodifiable Map. **Do not use `==` to check whether copying occurred**, and do not synchronize (*synchronize*) based on the identity of objects returned by these factories. Rely on the contract for content and unmodifiability.

## 9. Common Mistakes and Misconceptions

| Misconception | Reality | How to handle |
| --- | --- | --- |
| "`HashMap` allows `null`, so `Map.copyOf(hashMap)` does too." | The factory forbids `null` for both keys and values. | Validate the source and decide a policy before copying. |
| "`null` values will be automatically skipped." | `Map.copyOf` throws `NullPointerException`. | Filter only when business rules allow; never silently drop entries. |
| "`Map.copyOf(null)` creates an empty Map." | Throws `NullPointerException`. | If you want an empty Map, call `Map.of()` with the appropriate target type. |
| "Once `Map<String,Integer>` is declared, `null` is impossible." | Generics do not guarantee non-null. | Validate data or use an appropriate non-null contract/analysis. |
| "The factory will return a Map with partial data before hitting `null`." | The call fails with an exception and returns no successful result. | Handle errors and preserve data consistency. |
| "`Map.copyOf` preserves `LinkedHashMap` order." | Result iteration order is not guaranteed. | Sort explicitly when needed. |
| "`Map.copyOf` clones the inner objects too." | Only a snapshot of mappings; referenced objects can be mutable. | Use immutable keys/values or deep-copy per business needs. |
| "`Map.copyOf` always allocates a new instance." | May reuse a suitable unmodifiable Map. | Do not depend on object identity. |

**A note on runtime errors:** if the source is created by another factory call, such as `Map.of("An", null)`, `NullPointerException` is thrown **at source creation time**; it never even reaches `Map.copyOf`. Identify the exact step that actually failed in the stack trace, rather than just looking at the result variable name.

## 10. Self-Check Exercises

Assume the snippets are placed inside a method, with `import java.util.HashMap`, `java.util.Map`:

~~~java
Map<String, Integer> a = new HashMap<>();
a.put("x", 1);
a.put(null, 2);

Map<String, Integer> b = new HashMap<>();
b.put("x", null);

Map<String, Integer> c = new HashMap<>();
c.put("x", 1);
c.put("y", 2);

// Predict for yourself:
// 1. What does Map.copyOf(a) do?
// 2. What does Map.copyOf(b) do?
// 3. Is Map.copyOf(c) valid?
// 4. After copying c, if c.put("z", 3), does the copy have "z"?
// 5. What does Map.copyOf(null) return?
~~~

**Answers:**

1. `Map.copyOf(a)` throws `NullPointerException` because `a` contains a **`null` key**.
2. `Map.copyOf(b)` throws `NullPointerException` because `b` contains a **`null` value**.
3. `Map.copyOf(c)` is valid: all keys and values are non-`null`.
4. No. The copy does not reflect mappings added to the source Map after creation.
5. Throws `NullPointerException`, rather than creating an empty Map.

**Follow-up question:** How can you still store the state "key `"x"` exists without a value yet" while creating an unmodifiable Map with `Map.copyOf`? One way is to model the value using a non-`null` object (such as `Optional<Integer>` or a dedicated status type), and align on the meaning of that type with API consumers.

## 11. Takeaways and Official Documentation

- **`Map.copyOf` rejects three cases**: a `null` source, any `null` key, or any `null` value.
- `HashMap`/`LinkedHashMap` may contain `null`, but that does not make the input valid for `Map.copyOf`.
- `Map.of`, `Map.ofEntries`, and `Map.entry` also prohibit `null`.
- The result of `Map.copyOf` is unmodifiable and does not reflect subsequent mapping changes in the source Map, but it does not automatically deep-copy key/value objects.
- Handling missing data is a **business decision**: fail fast, intentionally drop the entry, or represent the missing state with a non-`null` type. The factory does not decide for you.

Standard references:

- [Java SE 17 API — `Map.copyOf` and the unmodifiable Map contract](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map))
- [Java SE 17 API — `HashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HashMap.html)
- [Java SE 17 API — `Map.of`, `Map.ofEntries`, `Map.entry`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)

**Conclusion:** Before calling `Map.copyOf(source)`, do not just ask "is source a Map?", also ensure **source, every key, and every value are non-`null`**. This is an API rule that still applies in modern Java.
