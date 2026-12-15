# Shallow Copy of Keys and Values with `Map.copyOf`

**Topic:** `Map.copyOf` — Java 10 and later. This lesson explains exactly what is copied when calling `Map.copyOf(source)`, why the **mapping structure** can no longer be modified while **key and value objects** may still change, and how to create a safer copy when a map contains mutable data. This is still applicable Java knowledge; complete examples are verified with `javac --release 10`.

## 1. What does `Map.copyOf` guarantee?

`Map.copyOf` is a static factory method added in Java 10. It accepts a `Map` and returns an **unmodifiable Map** containing the key–value mappings of the input at the time of copying.

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("java", 10);

Map<String, Integer> snapshot = Map.copyOf(source);
~~~

This is an **illustrative snippet inside a method**, assuming `Map` and `HashMap` are imported.

Two important consequences:

1. **The returned map cannot be modified:** operations that update mappings, such as `put`, `remove`, `clear`, or `replace`, are unsupported. On actual modification attempts against an unmodifiable map, you may get `UnsupportedOperationException`.
2. **Modifying mappings in `source` afterward does not change the mappings in `snapshot`:** if you call `source.put("other", 20)`, `snapshot` does not automatically gain the key `"other"`.

However, this guarantee **does not mean every key and every value has been deep-copied**. If `source` contains mutable objects, the result map can still hold the **same references** to those exact objects.

### Three layers to distinguish

| Data layer | What does `Map.copyOf` do? | What can still change? |
| --- | --- | --- |
| The map's set of key–value pairs | Creates a logically unmodifiable result, decoupled from structural changes to source | Cannot add/remove/replace entries through the result |
| Objects used as **keys** | Retains the supplied key objects, does not automatically deep-copy | If a key is mutable, its state/`equals`/`hashCode` can change |
| Objects used as **values** | Retains the supplied value objects, does not automatically deep-copy | Properties of the value, or nested lists/maps inside the value, can be mutated through another reference |

In other words, an **unmodifiable map** is a property of the outer mapping structure; it does not guarantee **deep immutability** of the entire object graph.

## 2. A short example: the copy preserves structure, not freezing values

Suppose a map's values are user permission lists:

~~~java
var permissions = new ArrayList<>(List.of("read"));

Map<String, List<String>> source = new HashMap<>();
source.put("alice", permissions);

Map<String, List<String>> copied = Map.copyOf(source);
~~~

This is an **illustrative snippet inside a method**. There are two completely different kinds of mutations:

~~~java
source.put("bob", List.of("write")); // modifies only source structure
permissions.add("admin");          // mutates the List object used as value
~~~

Afterward:

- `copied.containsKey("bob")` remains `false`, because `Map.copyOf` kept a separate set of mappings.
- `copied.get("alice")` still points to the **`permissions` list**; it may already contain `"admin"`.
- `copied.put("carol", List.of("read"))` is rejected, yet `copied.get("alice").add("audit")` can succeed because `add` is called on the **ArrayList used as value**, not on the outer map.

The easiest mistake to make is confusing **"cannot `put` into the map"** with **"cannot modify anything accessed through the map"**. With `Map<K, V>`, `V` can be a completely independent mutable data structure.

## 3. Runnable example: mutating source and value after `copyOf`

Save with the exact filename **`MapCopyShallowValuesDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MapCopyShallowValuesDemo {
    public static void main(String[] args) {
        var roles = new ArrayList<>(List.of("read"));
        Map<String, List<String>> source = new HashMap<>();
        source.put("alice", roles);
        Map<String, List<String>> snapshot = Map.copyOf(source);

        source.remove("alice");
        source.put("bob", List.of("write"));
        System.out.println("snapshot-size=" + snapshot.size());
        System.out.println("has-alice=" + snapshot.containsKey("alice"));
        System.out.println("has-bob=" + snapshot.containsKey("bob"));

        roles.add("admin");
        System.out.println("snapshot-roles=" + snapshot.get("alice"));
        System.out.println("same-value-ref=" + (snapshot.get("alice") == roles));

        try {
            snapshot.put("carol", List.of("read"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("put=UnsupportedOperationException");
        }

        snapshot.get("alice").add("audit");
        System.out.println("after-inner-add=" + snapshot.get("alice"));
    }
}
~~~

Compile and run with a JDK supporting `--release 10`:

~~~bash
javac --release 10 MapCopyShallowValuesDemo.java
java MapCopyShallowValuesDemo
~~~

**Exact stdout:**

~~~text
snapshot-size=1
has-alice=true
has-bob=false
snapshot-roles=[read, admin]
same-value-ref=true
put=UnsupportedOperationException
after-inner-add=[read, admin, audit]
~~~

Step-by-step analysis:

1. `snapshot` was created when `source` only had the key `alice`. After `source.remove("alice")` and `source.put("bob", ...)`, the copy still has exactly one mapping, keeps key `alice`, and does not have `bob`.
2. `roles.add("admin")` mutates the list object that had been put into the map before copying. Because `snapshot.get("alice") == roles` is `true`, the returned value also shows `admin`.
3. `snapshot.put(...)` calls a mutator method on the outer map, so it throws `UnsupportedOperationException`.
4. `snapshot.get("alice").add("audit")` directly mutates the list serving as the value. That list is a mutable `ArrayList`, so the operation succeeds; an unmodifiable map cannot prevent it.

**Consequence:** `Map.copyOf` is a *defensive copy* for the **map structure**, not yet a copy that protects the state of mutable values. You must copy values separately if deeper immutability is desired.

## 4. Keys are also shallow-copied — especially dangerous for `hashCode` and `equals`

The risk with **mutable keys** is not just that a displayed key name changes. The map contract relies on `equals` and, in many implementations, `hashCode` to identify and look up keys.

Suppose a custom object is used as a key:

~~~java
static final class Key {
    private String name;

    Key(String name) {
        this.name = name;
    }

    void rename(String next) {
        this.name = next;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(name);
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Key
                && java.util.Objects.equals(name, ((Key) other).name);
    }
}
~~~

This is a **nested class declaration snippet** for explanation, not a standalone program. If `name` changes after the key has been added to the map, the `hashCode`/`equals` results can change too. That violates the expectation of **stable keys** and can cause lookups via `get`/`containsKey` to produce unexpected results. `Map.copyOf` **does not automatically convert keys into immutable keys** to fix this design flaw.

### Runnable example: the key reference is still the same object

Save **`MapCopyMutableKeyDemo.java`**:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class MapCopyMutableKeyDemo {
    static final class Key {
        private String name;

        Key(String name) {
            this.name = name;
        }

        void rename(String next) {
            this.name = next;
        }

        String name() {
            return name;
        }

        @Override
        public int hashCode() {
            return Objects.hashCode(name);
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof Key
                    && Objects.equals(name, ((Key) obj).name);
        }
    }

    public static void main(String[] args) {
        var key = new Key("team");
        Map<Key, Integer> source = new HashMap<>();
        source.put(key, 10);
        Map<Key, Integer> snapshot = Map.copyOf(source);

        var storedKey = snapshot.keySet().iterator().next();
        System.out.println("same-key-ref=" + (storedKey == key));
        System.out.println("key-before=" + storedKey.name());

        key.rename("renamed");
        System.out.println("key-after=" + storedKey.name());
        System.out.println("size=" + snapshot.size());
    }
}
~~~

Run:

~~~bash
javac --release 10 MapCopyMutableKeyDemo.java
java MapCopyMutableKeyDemo
~~~

**Exact stdout:**

~~~text
same-key-ref=true
key-before=team
key-after=renamed
size=1
~~~

The example intentionally **does not call `get` after changing `hashCode`** to avoid depending on bucket/index details of the implementation. It proves two stable facts: the copy keeps the same **reference to the key**, and the key state observed through the map changes when the object is mutated. The `Map.copyOf` contract does not guarantee that mutating a key after insertion is a safe operation.

**Practical guidelines:**

- Prefer **immutable** keys, such as `String`, `UUID`, numeric wrappers, or value object classes designed to be immutable.
- If a key is a custom object, the properties participating in `equals` and `hashCode` must remain **stable for as long as the object is used as a key**.
- Do not think calling `Map.copyOf` will "freeze" a key's fields. It does not perform a deep copy and does not disable setters.
- When a mutable key is unavoidable, you should usually convert it to a new **immutable key value object** from the identifying fields and build a new map; copying only the outer map will not solve it.

## 5. Comparing `Map.copyOf` with Other Ways to Create Maps

| Creation method | Structural changes through result | Do source changes reflect in result? | Key/value objects |
| --- | --- | --- | --- |
| `Map.copyOf(source)` (Java 10+) | Not supported | Does not reflect subsequent mapping changes in source | Retains key/value references; shallow copy |
| `Collections.unmodifiableMap(source)` | Not supported through wrapper | **May reflect**, because it is a view wrapping source | Retains references of backing map |
| `new HashMap<>(source)` | Supported (new map is mutable) | Does not reflect subsequent structural changes in source | Retains key/value references; shallow copy |
| `Map.of("x", value)` (Java 9+) | Not supported | No source map to observe | Retains passed-in value references |
| `Map.ofEntries(...)` (Java 9+) | Not supported | No source map to observe | Does not automatically deep-copy key/value objects |
| Map built manually from copied immutable keys/values | Depends on how result is finalized | Can isolate even nested internal state if designed properly | Author actively decides the copy depth |

**`Map.copyOf` can reuse an input that is already a suitable unmodifiable map**, so "copy" is not a promise to always allocate a new object or always have a different reference. The contract to rely on is modifiability and mapping content, not `snapshot != source`.

With `Collections.unmodifiableMap(source)`, callers cannot modify through the wrapper, but **anyone still holding the mutable source** can still change the data visible through the view. When you need a snapshot that does not follow the source, use `Map.copyOf` or an appropriate copy instead of a plain unmodifiable wrapper.

### Example checking a view and a snapshot

The code below is assumed to be inside a method and have imported `Map`, `HashMap`, `Collections`:

~~~java
Map<String, String> source = new HashMap<>();
source.put("a", "one");

Map<String, String> view = Collections.unmodifiableMap(source);
Map<String, String> snapshot = Map.copyOf(view);

source.put("b", "two");

System.out.println(view.size());     // 2
System.out.println(snapshot.size()); // 1
~~~

`view` is a live view; `snapshot` preserves the mappings at copy time. Since the values are immutable `String`s, this example also has no risk of mutating internal value state.

## 6. How to Copy Deeper for a Map Containing Value Lists

A common pattern is `Map<String, List<String>>`: the `String` keys are already immutable, but values may be mutable `ArrayList`s.

If you only do:

~~~java
Map<String, List<String>> result = Map.copyOf(source);
~~~

then only keys and list references are stored in the new map; **the inner lists are still the same objects**. To prevent callers from modifying nested lists and from seeing source list edits, we need to copy each list before calling `Map.copyOf`.

### Two-level algorithm

~~~java
static Map<String, List<String>> freeze(Map<String, ? extends List<String>> input) {
    Map<String, List<String>> prepared = new HashMap<>();

    for (Map.Entry<String, ? extends List<String>> e : input.entrySet()) {
        prepared.put(e.getKey(), List.copyOf(e.getValue()));
    }

    return Map.copyOf(prepared);
}
~~~

This is a **method declaration snippet**; `Map`, `HashMap`, and `List` imports are required. The copy is built in two layers:

1. **Value list layer:** `List.copyOf(e.getValue())` snapshots the list structure and rejects edits to the returned list.
2. **Map layer:** `Map.copyOf(prepared)` creates an unmodifiable map from the copied lists.

Because the keys are `String` and the list elements are also immutable `String`s, the example result keeps both **the mapping set and the string contents** stable. If keys or list elements are mutable objects, an appropriate copying/conversion step must be added; calling `copyOf` at two layers still **does not automatically become a general-purpose deep copy**.

### Runnable program: freezing a map and nested lists

Save **`MapCopyNestedSafeDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MapCopyNestedSafeDemo {
    static Map<String, List<String>> freeze(Map<String, ? extends List<String>> input) {
        Map<String, List<String>> prepared = new HashMap<>();

        for (Map.Entry<String, ? extends List<String>> e : input.entrySet()) {
            prepared.put(e.getKey(), List.copyOf(e.getValue()));
        }

        return Map.copyOf(prepared);
    }

    public static void main(String[] args) {
        var roles = new ArrayList<>(List.of("read"));
        Map<String, List<String>> source = new HashMap<>();
        source.put("alice", roles);

        Map<String, List<String>> frozen = freeze(source);
        roles.add("write");
        source.put("bob", List.of("read"));

        System.out.println("frozen-roles=" + frozen.get("alice"));
        System.out.println("frozen-size=" + frozen.size());

        try {
            frozen.get("alice").add("admin");
        } catch (UnsupportedOperationException expected) {
            System.out.println("nested-add=UnsupportedOperationException");
        }

        try {
            frozen.put("bob", List.of("read"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("outer-put=UnsupportedOperationException");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 MapCopyNestedSafeDemo.java
java MapCopyNestedSafeDemo
~~~

Stdout:

~~~text
frozen-roles=[read]
frozen-size=1
nested-add=UnsupportedOperationException
outer-put=UnsupportedOperationException
~~~

`roles.add("write")` modifies the original list, but the `List.copyOf` list inside `frozen` does not change. `source.put("bob", ...)` also does not change `frozen`'s set of mappings. Both layers reject modifications through the result.

Because the lists have `String` elements, this example is simple enough to illustrate an *immutable data snapshot* in domain terms. However, the `freeze` method here is **intentionally for `Map<String, List<String>>`**; do not advertise it as a deep-copy algorithm for every `Map<K, V>`.

## 7. Using `Map.copyOf` in Constructors and Return Types

When designing an object with an initial state map, the following pattern helps block modifications to the **map structure** from callers:

~~~java
public final class Settings {
    private final Map<String, String> entries;

    public Settings(Map<String, String> input) {
        this.entries = Map.copyOf(input);
    }

    public Map<String, String> entries() {
        return entries;
    }
}
~~~

This is an **illustrative class definition**, requiring `import java.util.Map` if saved to a file. Because both keys and values are immutable `String`s, callers cannot modify the map structure and cannot mutate internal state of the strings. The getter can directly return the field that is already an unmodifiable map; there is no need to call `Map.copyOf(entries)` on every read just to "copy again".

If values are mutable objects such as `UserProfile` with setters, `Map.copyOf(input)` in the constructor **does not yet protect value state**. You should switch to an immutable data transfer object or copy the necessary data of each value before storing. Be especially careful when this object holds a map used as a cache, permission list, configuration, or API response model.

### Internal state that continues to be modified after the constructor

Sometimes a class has a mutable `HashMap` because it needs to accept updates:

~~~java
private final Map<String, String> values = new HashMap<>();

public void putValue(String key, String value) {
    values.put(key, value);
}

public Map<String, String> snapshot() {
    return Map.copyOf(values);
}
~~~

These are **illustrative members inside a class**. `snapshot()` gives callers a structurally unmodifiable copy at the time of the call; the internal map can still be modified via `putValue`. With immutable `String`s, old snapshots are not affected by subsequent entry updates.

Name it clearly as `snapshot()` when describing "point-in-time snapshot" behavior, unlike `Collections.unmodifiableMap(values)` which is a **view whose observed content can change over time** when the backing map is modified.

**Multithreading note:** if the source `HashMap` is modified concurrently without synchronization, `Map.copyOf(source)` does not automatically ensure an atomic or thread-safe snapshot. Use proper synchronization or state ownership before taking a copy.

## 8. Null, Duplicate Keys, and Errors to Distinguish

`Map.copyOf` has its own input preconditions:

- `source == null` causes `NullPointerException`.
- A source map containing a **null key** causes `NullPointerException` when copying.
- A source map containing a **null value** also causes `NullPointerException` when copying.
- A valid `Map` already has only **one mapping per key under `equals`**; therefore, a "duplicate key error on a `Map.copyOf` input" is not like `Map.of("a", 1, "a", 2)`. With `Map.of`, duplicate keys throw `IllegalArgumentException` upon creation.
- On the unmodifiable result map, update operations like `put` are unsupported. However, `UnsupportedOperationException` is different from `NullPointerException` when **creating a map from invalid data**.

### Runnable program: null constraints and views

Save **`MapCopyConstraintsDemo.java`**:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Collections;

public class MapCopyConstraintsDemo {
    static void expectNullPointer(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=allowed");
        } catch (NullPointerException expected) {
            System.out.println(label + "=NullPointerException");
        }
    }

    public static void main(String[] args) {
        Map<String, String> withNullValue = new HashMap<>();
        withNullValue.put("key", null);
        expectNullPointer("null-value", () -> Map.copyOf(withNullValue));

        Map<String, String> withNullKey = new HashMap<>();
        withNullKey.put(null, "value");
        expectNullPointer("null-key", () -> Map.copyOf(withNullKey));

        expectNullPointer("null-source", () -> Map.copyOf(null));

        Map<String, String> source = new HashMap<>();
        source.put("a", "one");
        Map<String, String> live = Collections.unmodifiableMap(source);
        Map<String, String> snapshot = Map.copyOf(live);

        source.put("b", "two");
        System.out.println("live-size=" + live.size());
        System.out.println("snapshot-size=" + snapshot.size());
    }
}
~~~

Compile and run:

~~~bash
javac --release 10 MapCopyConstraintsDemo.java
java MapCopyConstraintsDemo
~~~

Result:

~~~text
null-value=NullPointerException
null-key=NullPointerException
null-source=NullPointerException
live-size=2
snapshot-size=1
~~~

`HashMap` is used as the source because this implementation can hold null keys/values; `Map.copyOf` is not allowed to accept those null entries. The last two lines also confirm that `unmodifiableMap` is a view, whereas the copy from `Map.copyOf` does not reflect later added mappings.

## 9. Why should you not infer "immutable" from a variable name or return type?

The following declarations are **not equivalent** in state protection:

~~~java
final Map<String, List<String>> field = source;
Map<String, List<String>> shallow = Map.copyOf(source);
Map<String, List<String>> deepEnough = freeze(source);
~~~

This is an **illustrative snippet inside a method**; `freeze` is the method from section 6. Meaning:

- `final` only prevents reassigning the `field` variable; the map itself and its values may still be mutable.
- `shallow` protects the outer map structure, but the value lists are still referenced directly.
- `deepEnough` in the example copies the map structure **and** the value lists, assuming keys and elements are immutable `String`s.

Declaring a return type as `Map<K, V>` also does not say whether the caller can call `put`. `Map` is an interface with *optional* modification operations. Document the contract clearly as "returns an unmodifiable snapshot". Conversely, `Collections.unmodifiableMap` is not a snapshot despite having "unmodifiable" in its name.

### When keys or values are mutable objects

Do not try to write a "deepCopyMap" function simply with:

~~~java
return Map.copyOf(original);
~~~

and claim you have a deep copy. With mutable objects, you must decide the **exact copy semantics**: which fields to copy, how to handle nested collections, whether identity needs to be preserved, and how to ensure keys have stable `equals`/`hashCode`. An immutable value object or DTO can be a clearer choice than arbitrarily copying everything.

If keys are `String` yet values are `List<User>` where `User` is mutable, `Map.copyOf` + `List.copyOf` only freezes **two collection layers**; the `User` objects can still be mutated. When truly immutable state is required, you must convert each `User` into an immutable value or copy the necessary data of each element.

## 10. Common Confusions and How to Avoid Them

| Confusion | Reality | How to handle |
| --- | --- | --- |
| "`Map.copyOf` deep-copies both keys and values." | Only protects the mapping structure; key/value objects are still referenced | Copy each layer and use immutable value objects if needed |
| "The value is an `ArrayList` but nothing can be added because the map is unmodifiable." | `snapshot.get(key).add(...)` can still mutate the list if the value is a mutable list | Call `List.copyOf` on values before `Map.copyOf` on the outer map |
| "Renaming a key does not affect a map after `copyOf`." | A mutable key is still the same object; changing `equals`/`hashCode` can break lookup | Use immutable keys with stable identifying state |
| "`Map.copyOf` always creates a new object." | May reuse a suitable unmodifiable input | Check contract behavior, do not rely on `==` |
| "`Collections.unmodifiableMap` is a snapshot." | It is a view over a backing map | Use `Map.copyOf` when decoupling from source changes is needed |
| "`new HashMap<>(source)` is also an unmodifiable snapshot." | A new HashMap is generally modifiable, yet still a shallow copy | Use `Map.copyOf` after processing if unmodifiability is needed |
| "If the source map has null, `copyOf` will skip it." | Throws `NullPointerException` | Validate/normalize data before copying |
| "`Map.copyOf` automatically synchronizes while the source is changing." | No atomic snapshot guarantee for unsynchronized mutable sources | Manage synchronization/state ownership explicitly |
| "Print order of `Map.copyOf` always matches the source." | Unmodifiable map factories do not guarantee iteration order | Do not rely on iteration order as a contract; if order is needed, design the API accordingly |
| "Catching `UnsupportedOperationException` and continuing means the data was edited." | Ignoring the exception does not perform the business operation | Edit an owned mutable collection properly, or create a new mutable copy |

**Regarding ordering:** the example programs intentionally print `size`, `containsKey`, and values by key rather than directly printing a multi-entry map and assuming a specific order. Do not rely on `Map.copyOf` iteration order for application logic.

## 11. Testing Checklist for an API Using `Map.copyOf`

When reviewing a constructor, getter, or service returning a map, ask these questions:

1. **Map layer:** after taking a snapshot, does adding/removing/replacing entries in the source change the snapshot's `size`, `containsKey`, or `get`?
2. **Modifiability through the result:** are `put`, `remove`, `clear` on the returned API rejected?
3. **Value layer:** if a value is a mutable `List`, `Map`, or domain object, does mutating the value elsewhere show up through the snapshot? If unwanted, has it been copied/value-frozen?
4. **Key layer:** does any key contain mutable fields participating in `equals` or `hashCode`? If so, replace with a stable key.
5. **Null:** could the input contain `null` keys/values? If so, the validator must handle it before `Map.copyOf`.
6. **Data ownership:** which callers still hold references to the source and nested objects? Who is allowed to mutate those objects?
7. **Multithreading:** could the source be mutated by another thread while taking the snapshot? Is proper synchronization in place?
8. **Public contract:** do method names and documentation explicitly state an unmodifiable snapshot, or just say a vague "read-only map"?
9. **Java compatibility:** `Map.copyOf` requires Java 10 or later; Java 17+ projects use it normally without needing older workarounds.
10. **Deep value immutability:** if the structure has multiple nested layers, is it clear up to which layer it is immutable and where it is only a shallow copy?

A test that only verifies `snapshot.put(...)` throws `UnsupportedOperationException` is **not enough** to confirm there is no aliasing. You must test both **structural source changes** and **state mutations on mutable keys/values**.

## 12. Exercises and Answers

**Question 1.** Given the code:

~~~java
Map<String, StringBuilder> source = new HashMap<>();
var value = new StringBuilder("A");
source.put("key", value);
var copied = Map.copyOf(source);
value.append("B");
~~~

Assuming this is inside a method, what does `copied.get("key").toString()` evaluate to?

**Question 2.** `Map.copyOf(source)` has completed, and then `source.clear()` is called. Does this erase the entries in the `copyOf` result?

**Question 3.** Given `Map<String, List<String>>` where the value lists can be modified, why is using only `Map.copyOf` insufficient? What extra step is needed?

**Question 4.** A key has `hashCode` based on a `name` field and a caller can change `name` via a setter. Does using `Map.copyOf` fix that risk?

**Question 5.** How does `Collections.unmodifiableMap(source)` differ from `Map.copyOf(source)` if `source` is still mutable?

**Question 6.** What will `Map.copyOf` do if given a source map with a `null` key or value?

**Question 7.** Given `Map.copyOf(Map<String, List<User>>)` where each `User` has setters, is also calling `List.copyOf` on the values enough to guarantee deep immutability?

**Answers:**

1. `"AB"` — same `StringBuilder` reference; copying the map does not freeze value contents.
2. No — subsequent structural changes to the source do not remove mappings from the copy.
3. Copy each value list with `List.copyOf` (or convert to equivalent immutable data), then call `Map.copyOf` on the outer map; with immutable `String` elements, this protects all layers in the example.
4. No — `copyOf` retains key objects; keys whose state is used for `equals`/`hashCode` must remain stable.
5. `unmodifiableMap` is a live view that can reflect changes to the source; `copyOf` creates a snapshot of mappings.
6. Throws `NullPointerException`.
7. Not yet — `List.copyOf` is also a shallow copy of the `User` elements; each `User` must be converted/copied into an immutable form if that is required.

## 13. Current API and Language Documentation

- **Oracle Javadoc — `Map.copyOf`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)
- **Oracle Javadoc — `List.copyOf`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)
- **Oracle Javadoc — `Collections.unmodifiableMap`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#unmodifiableMap(java.util.Map)
- **Oracle Javadoc — `HashMap`:** https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashMap.html
- **Java SE collections — Unmodifiable Maps:** https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html
- **JEP 286 — Local-Variable Type Inference (Java 10):** https://openjdk.org/jeps/286

**Conclusion:** `Map.copyOf` prevents modification of **the outer mappings**, but it **keeps references to each key and value**. If keys or values are mutable, the returned map is not yet a deeply immutable snapshot. To keep data safe at API boundaries, use immutable keys, decide the copy depth for values explicitly, and copy each required layer before creating the unmodifiable map.