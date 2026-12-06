# Dynamic Type Safety with Collections.checkedCollection Wrappers

## 1. Why is runtime type checking needed?

Generics help the compiler check collection element types at compile time. For example, `List<String>` only accepts strings through ordinary type-checked calls. However, in real-world Java applications, a collection can be shared via **raw types**, older APIs not yet using generics, reflection, or an integration boundary that does not preserve type information. When a write path bypasses generic checks, wrong-type data can slip into the collection and only cause `ClassCastException` when reading elements later.

Java provides the `Collections.checked...` family of methods to add **dynamic type checking** onto a collection or map. This group of APIs was introduced in Java 5 and remains valuable in modern Java when creating a safe boundary with legacy code or code without full generic checking.

Example:

```java
List<String> names = new ArrayList<>();
List<String> checked = Collections.checkedList(names, String.class);
```

When code using a raw type tries to insert an integer via `checked`, the wrapper checks the type at runtime and throws `ClassCastException` immediately on the insertion operation.

**Core point:** a checked wrapper helps detect wrong-type data **at write paths going through the wrapper**. It does not fully reify generics, does not automatically fix existing invalid data, and cannot stop another alias from writing directly to the backing collection.

After this lesson, you should be able to:

1. Choose the right variant: `checkedCollection`, `checkedList`, `checkedSet`, `checkedQueue`, or `checkedMap`.
2. Understand how to pass `Class<E>` as a type token to check elements, keys, and values.
3. Distinguish the wrapper collection from the backing collection and any existing aliases.
4. Recognize the limitations of type checking when elements are nested generics such as `List<String>`.
5. Choose appropriately between checked, unmodifiable, and synchronized wrappers.
6. Apply dynamic checking at integration boundaries while keeping generic type safety in new code.

## 2. Mechanism of a checked wrapper

The methods in `java.util.Collections` create a **type-checked view** wrapping an existing collection or map. They do not create an independent copy.

```java
Collection<String> backing = new ArrayList<>();
Collection<String> checked =
        Collections.checkedCollection(backing, String.class);

checked.add("hello");       // Hợp lệ.
checked.add("world");       // Hợp lệ.
// checked.add(42);         // Lỗi biên dịch nếu gọi qua kiểu generic đúng.
```

Both references `backing` and `checked` look at the same underlying data:

- Adding through `checked` updates the backing collection.
- Removing through `checked` also removes from the backing collection.
- Changes made via another alias pointing directly to the backing collection are also visible through `checked`.
- The wrapper does not automatically copy, sanitize, or validate all pre-existing data.

### 2.1. Checking happens at runtime

To see the value of the wrapper, look at code with a raw type:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class CheckedListDemo {
    public static void main(String[] args) {
        List<String> backing = new ArrayList<>();
        List<String> safe =
                Collections.checkedList(backing, String.class);

        safe.add("An");

        // Mô phỏng một API cũ chỉ biết raw List.
        List rawView = safe;
        try {
            rawView.add(Integer.valueOf(42));
        } catch (ClassCastException rejected) {
            System.out.println("Rejected: " + rejected.getClass().getSimpleName());
        }

        System.out.println(safe); // [An]
    }
}
```

Output:

```text
Rejected: ClassCastException
[An]
```

The compiler may emit raw-type warnings on `List rawView = safe` and `rawView.add(...)`. What matters is that the wrapper receives the add call, checks `String.class`, and rejects the integer **before it enters the backing list**.

Without the wrapper, the raw collection could accept the integer; the error would usually only surface when reading code runs and the compiler inserts an implicit cast to `String`.

### 2.2. Type token `Class<E>` specifies which runtime type is accepted

`Collections.checkedCollection` has the signature:

```java
public static <E> Collection<E> checkedCollection(
        Collection<E> c, Class<E> type)
```

`type` is a `Class<E>` object used as a **type token**. The wrapper checks whether an element belongs to the specified class when an addition operation passes through the wrapper.

Example:

```java
Collection<Number> numbers =
        Collections.checkedCollection(new ArrayList<>(), Number.class);

numbers.add(Integer.valueOf(10)); // Hợp lệ.
numbers.add(Double.valueOf(2.5)); // Hợp lệ.
// numbers.add("ten");            // Bị từ chối ở compile time với kiểu đúng.
```

If legacy code calls through a raw view to insert a `String`, the wrapper also rejects it because `String` is not a subtype of `Number`.

A type token is a **runtime Class**, so it fits types expressible as class literals like `String.class`, `Number.class`, `Order.class`. It cannot fully represent erased generic type arguments.

## 3. Variants of `Collections.checked...`

Java provides checked wrappers corresponding to many collection and map interfaces. Choose the variant that preserves the data type contract the API exposes.

| Method | Return type | Checks |
| --- | --- | --- |
| `checkedCollection(c, type)` | `Collection<E>` | Each element |
| `checkedList(list, type)` | `List<E>` | Elements in list |
| `checkedSet(set, type)` | `Set<E>` | Elements in set |
| `checkedSortedSet(set, type)` | `SortedSet<E>` | Elements in sorted set |
| `checkedNavigableSet(set, type)` | `NavigableSet<E>` | Elements in navigable set |
| `checkedQueue(queue, type)` | `Queue<E>` | Elements in queue |
| `checkedDeque(deque, type)` | `Deque<E>` | Elements in deque |
| `checkedMap(map, keyType, valueType)` | `Map<K,V>` | Both keys and values |
| `checkedSortedMap(map, keyType, valueType)` | `SortedMap<K,V>` | Both keys and values |
| `checkedNavigableMap(map, keyType, valueType)` | `NavigableMap<K,V>` | Both keys and values |

Specialized methods retain the needed interface type. For example, if an API requires `NavigableSet<E>` and code needs `lower()`, `floor()`, or `ceiling()`, use `checkedNavigableSet` instead of downgrading to `Collection<E>`.

### 3.1. Examples of checked wrappers for collection types

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Queue;
import java.util.Set;

List<String> list = Collections.checkedList(
        new ArrayList<>(), String.class);

Set<String> set = Collections.checkedSet(
        new HashSet<>(), String.class);

Queue<String> queue = Collections.checkedQueue(
        new ArrayDeque<>(), String.class);

Deque<String> deque = Collections.checkedDeque(
        new ArrayDeque<>(), String.class);
```

With sorted/navigable collections:

```java
import java.util.Collections;
import java.util.NavigableSet;
import java.util.TreeSet;

NavigableSet<String> sorted = Collections.checkedNavigableSet(
        new TreeSet<>(), String.class);

sorted.add("beta");
sorted.add("alpha");

System.out.println(sorted.first()); // alpha
```

The wrapper preserves the ordering characteristics of the backing collection. It **does not change the comparator** and does not turn an unordered collection into an ordered one.

### 3.2. Using checked map to check both key and value

`checkedMap` takes two type tokens:

```java
public static <K, V> Map<K, V> checkedMap(
        Map<K, V> m, Class<K> keyType, Class<V> valueType)
```

Example:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> backing = new HashMap<>();
Map<String, Integer> checked =
        Collections.checkedMap(backing, String.class, Integer.class);

checked.put("retryCount", 3); // Hợp lệ.

// Code raw cố đưa key/value sai kiểu sẽ bị từ chối:
Map raw = checked;
try {
    raw.put(Integer.valueOf(7), "wrong");
} catch (ClassCastException rejected) {
    System.out.println("Invalid key or value");
}
```

Both key and value are checked against their respective type tokens. For a map holding a broad value type, pick the type token matching the contract: `Number.class` allows `Integer` and `Double`; `Integer.class` only allows Integer objects.

The `checkedSortedMap` and `checkedNavigableMap` variants preserve the sorting/navigation contract of the backing map while checking key and value types against the supplied tokens.

## 4. Map views and write paths through entries

A `Map<K,V>` also provides views such as `keySet()`, `values()`, and `entrySet()`. Views provided by a checked map continue to belong to the wrapper and must enforce type-checking rules on valid mutation operations.

Example reading and updating a value via an entry:

```java
Map<String, Integer> counts = Collections.checkedMap(
        new HashMap<>(), String.class, Integer.class);

counts.put("orders", 4);

Map.Entry<String, Integer> entry =
        counts.entrySet().iterator().next();

entry.setValue(5); // Hợp lệ.
System.out.println(counts.get("orders")); // 5
```

If legacy code holds a raw `Map.Entry` and tries to call `setValue("five")` on an entry obtained from a checked map, that operation is subject to type checking by the checked entry view. When writing adapters or frameworks, test mutation paths through `entrySet()` as well, not just `put()`.

The views still reflect the backing map; they are not copies. If another alias holds the original map and modifies it directly, the checked map cannot check operations that bypass the wrapper.

## 5. Important limitation: aliases of the backing collection can bypass checks

A checked wrapper only checks operations that pass through **the wrapper itself**. If code still holds a reference to the backing collection and writes through that reference, checking is bypassed.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
List<String> checked = Collections.checkedList(
        backing, String.class);

List rawBacking = backing; // Alias trực tiếp tới collection nền.
rawBacking.add(Integer.valueOf(99)); // Không đi qua checked wrapper.

// Lúc đọc qua kiểu String, cast ngầm có thể gây ClassCastException.
String value = checked.get(0);
```

The line `rawBacking.add(99)` does not call a method on `checked`, so the wrapper has no opportunity to validate. When `checked.get(0)` returns the actual element, the compiler inserts a cast to `String` at the caller and the error appears only then.

### 5.1. How to maintain the checking boundary

If you want the wrapper to genuinely protect write paths, manage ownership:

- Only share the checked wrapper with code permitted to modify.
- Keep the backing collection reference private; do not leak it externally.
- Avoid returning the backing collection via getters or callbacks.
- When receiving a collection from outside, consider making a checked copy before exposing it.
- If an alias must be kept for compatibility, clearly document which alias may modify and which write paths are untrusted.

Example encapsulating the backing collection:

```java
final class NameRegistry {
    private final List<String> backing = new ArrayList<>();
    private final List<String> names =
            Collections.checkedList(backing, String.class);

    public void add(String name) {
        names.add(name);
    }

    public List<String> view() {
        return Collections.unmodifiableList(names);
    }
}
```

In this example, callers only receive an unmodifiable view; additions go through the registry's method. Keeping `backing` private prevents exposing a direct write alias. If a mutable view needs to be returned to a trusted component, clearly establish who owns modification rights.

### 5.2. The wrapper does not sanitize pre-existing invalid-type data

If the backing collection was already polluted with data before creating the checked wrapper, the wrapper does not automatically scan and remove those elements. Creating a wrapper is not a data migration step.

The sequence should be:

1. Identify the data source and any held aliases.
2. If old data may have the wrong type, iterate and validate each element.
3. Create a new collection containing only valid data.
4. Wrap the new collection in a checked wrapper if raw/legacy boundary protection is still needed.
5. Stop sharing the old collection with uncontrolled write paths.

Example transferring data safely:

```java
List<?> incoming = obtainLegacyValues();
List<String> validated = new ArrayList<>();

for (Object value : incoming) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("Expected String");
    }
    validated.add(text);
}

List<String> checked = Collections.checkedList(
        validated, String.class);
```

This snippet uses pattern matching `instanceof` in modern Java. If business logic allows `null` elements, add a separate rule because `value instanceof String` returns false for `null`.

## 6. Type erasure: checks runtime class, not nested generics

`checkedCollection` accepts `Class<E>`, so it can check the runtime class of each element. However, generic type arguments are usually erased at runtime. You cannot write:

```java
// Không tồn tại class literal kiểu generic:
// List<String>.class
```

Therefore, you cannot ask a standard wrapper to deeply check that each element is a `List<String>` rather than a `List<Integer>`.

Example:

```java
@SuppressWarnings("unchecked")
Class<List<String>> impossibleToken = (Class<List<String>>) (Class<?>) List.class;
```

The cast above only creates a type token reference with a forced compile-time generic type; the runtime object is still `List.class`. It **contains no `String` information** and does not make deep checking possible.

When wrapping a collection of lists:

```java
Collection<List<String>> groups =
        Collections.checkedCollection(
                new ArrayList<>(),
                (Class) List.class);
```

This token cast only illustrates the limitation; the compiler will issue raw/unchecked warnings and the wrapper only verifies that the element is a `List` object. A `List<Integer>` will still pass that class check.

### 6.1. Checking nested generics requires a dedicated validator

If the contract requires every element to be a `List<String>`, validate both structure and elements:

```java
static boolean isStringList(Object value) {
    if (!(value instanceof List<?> list)) {
        return false;
    }

    for (Object item : list) {
        if (item != null && !(item instanceof String)) {
            return false;
        }
    }
    return true;
}
```

After validation, data can be transferred into a new typed structure. If subsequent writes must also be protected, build a dedicated abstraction with a validator checking each added list, or design the API so callers cannot mutate sublists arbitrarily.

Do not use a `Class<List>` and claim the collection has been checked as `List<String>`. **Checking the raw class and checking generic arguments are two different levels.**

## 7. Null and checked wrappers

A type token does not impose a policy forbidding `null`. Whether `null` is accepted still depends on the backing collection/map.

In principle, `Class.cast(null)` returns `null`; therefore a checked wrapper does not reject `null` solely for not being an instance of the token class. Afterward, the backing collection decides whether to accept `null`.

| Backing collection | `checkedList(..., String.class).add(null)` |
| --- | --- |
| `ArrayList` | Accepts `null` |
| `LinkedList` | Accepts `null` |
| `CopyOnWriteArrayList` | Accepts `null` |
| `TreeSet` wrapped with checked set | Depends on comparator/natural ordering rules; usually rejects `null` |
| `ArrayDeque` wrapped with checked deque | Rejects `null` per deque contract |

For maps, a checked wrapper checks key/value types; it does not replace the backing map's null policy. `HashMap` may accept null keys/values, while `TreeMap` with natural ordering usually rejects null keys.

`null` can be valid as far as the type token is concerned yet still invalid under the collection contract. When designing an API, specify nullability separately and validate if a stricter policy is desired.

## 8. Distinguishing checked, unmodifiable, and synchronized wrappers

The `Collections` wrapper families solve different problems. Do not substitute one for another.

| Wrapper | Goal | What it does not do |
| --- | --- | --- |
| `checkedList` / `checkedCollection` | Checks runtime class of elements added via the wrapper | Does not prevent modifying valid data, does not synchronize threads |
| `unmodifiableList` / `unmodifiableCollection` | Blocks mutation operations via the returned view | Does not prevent other aliases from modifying the backing collection |
| `synchronizedList` / `synchronizedCollection` | Synchronizes operations through the wrapper | Does not automatically guarantee safe iteration without locking the right monitor |
| `checkedMap` | Checks key/value types when adding via the wrapper | Does not make the map immutable or thread-safe |

Multiple wrappers can be combined when genuinely needed, yet you must understand the outermost wrapper and shared access paths.

Example checked + unmodifiable:

```java
List<String> backing = new ArrayList<>();
List<String> checked =
        Collections.checkedList(backing, String.class);
List<String> readOnly =
        Collections.unmodifiableList(checked);

checked.add("safe"); // Hợp lệ.
System.out.println(readOnly); // [safe]

// readOnly.add("other"); // UnsupportedOperationException
```

The `readOnly` view prevents callers from modifying through it; `checked` still checks types when the owner adds data. However, if `backing` leaks through an alias, direct changes still appear in both views.

Example checked + synchronized:

```java
List<String> checked = Collections.checkedList(
        new ArrayList<>(), String.class);

List<String> shared =
        Collections.synchronizedList(checked);

shared.add("one");

synchronized (shared) {
    for (String value : shared) {
        System.out.println(value);
    }
}
```

The outer synchronized wrapper synchronizes operations through `shared`. When iterating a collection view, synchronize on the wrapper itself per the `synchronizedList` contract. If another thread modifies the backing collection directly without locking the same monitor, synchronization guarantees are broken.

If the system needs checked, synchronized, and read-only together, design the wrapper order and access permissions clearly; avoid sharing the backing collection outside controlled layers.

## 9. Practical application: ingesting data from a legacy API

Suppose a modern module uses `List<String>` to store event codes, while a legacy API only accepts a raw `Collection`. We can place a checked wrapper as a boundary:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;

final class EventCodes {
    private final Collection<String> codes =
            Collections.checkedCollection(
                    new ArrayList<>(), String.class);

    public void acceptLegacy(Collection rawInput) {
        // Mỗi phần tử được thêm qua checked collection.
        codes.addAll(rawInput);
    }

    public List<String> snapshot() {
        return List.copyOf(codes);
    }
}
```

If `rawInput` contains a non-`String` element, the add operation through `codes` will detect and reject it. The checked wrapper checks element types before delegating the collection addition to the backing collection. Even so, that does not turn the entire business processing into a transaction: if there is other validation, I/O errors, or updates to multiple related structures, validate into a temporary collection and commit using an atomic mechanism appropriate for the system.

Example validating before adding:

```java
public void acceptLegacyAtomically(Collection<?> input) {
    List<String> validated = new ArrayList<>();

    for (Object item : input) {
        if (!(item instanceof String code)) {
            throw new IllegalArgumentException("Invalid event code");
        }
        validated.add(code);
    }

    codes.addAll(validated);
}
```

In a multithreaded environment, the validate-then-commit operation also needs synchronization if target state has coordination rules with other updates. A checked wrapper only handles class checking on writes; it does not create a transaction itself.

### 9.1. Configuration map with an explicit type boundary

Example map receiving configuration from a legacy plugin:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

final class PluginSettings {
    private final Map<String, String> values =
            Collections.checkedMap(
                    new HashMap<>(),
                    String.class,
                    String.class);

    public void putLegacy(Object key, Object value) {
        Map raw = values;
        raw.put(key, value); // Sai key/value sẽ bị từ chối.
    }

    public String get(String key) {
        return values.get(key);
    }
}
```

In real systems, let the compiler check types in new APIs and use checked wrappers at compatibility boundaries. If a plugin needs to pass multiple configuration types, define a concrete schema instead of widening the map to `Map<String, Object>` and relying solely on runtime checks.

## 10. Limitations and common mistakes

| Misconception | Reality |
| --- | --- |
| Creating a checked wrapper copies the collection | The wrapper is a view backed by the underlying collection |
| The wrapper automatically checks all old data | Checks focus on additions through the wrapper; old data is not automatically cleaned |
| A raw alias of the wrapper can insert wrong types | A raw alias pointing to the **wrapper** is still checked at runtime |
| A raw alias pointing to backing is also checked | No; it bypasses the wrapper |
| `checkedCollection(c, List.class)` guarantees `List<String>` | Only confirms the raw class is `List`, does not validate type arguments |
| A checked wrapper forbids `null` | A type token does not forbid null itself; the backing collection decides |
| A checked wrapper is thread-safe | No; separate synchronization or an appropriate concurrent structure is needed |
| A checked wrapper is also unmodifiable | No; valid modification operations are still permitted |
| An unmodifiable view protects backing from all changes | Other aliases can still modify backing |
| Checking only `put()` is enough for a checked map | Must watch mutation paths through map views and entries |
| `initialCapacity` or a type token limits collection size | No; a type token checks class, not capacity limits |
| Using a checked wrapper instead of compile-time generics is enough | Generics are still needed; the wrapper is a runtime defense layer at boundaries |

### 10.1. When should a checked wrapper not be used?

There is no need to wrap every collection in an application. Avoid adding unnecessary wrappers when:

- New code already enforces generics fully and has no raw/legacy boundary.
- You need to validate the deep structure of generic data, whereas a type token can only check the raw class.
- Data needs to be converted or normalized rather than merely rejecting wrong types.
- The actual requirement is capacity limits, synchronization, immutability, or persistence; a checked wrapper does not address those goals.
- The backing collection is directly modified by multiple uncontrolled aliases, making the wrapper boundary meaningless.

Use wrappers at **boundaries at risk of losing type safety**, such as adapters between legacy APIs and modern generic modules. The rest of the codebase should continue using specific generics so the compiler assists with checking.

## 11. Self-check exercises

### Exercise 1. Where does the raw reference point?

```java
List<String> backing = new ArrayList<>();
List<String> checked =
        Collections.checkedList(backing, String.class);

List raw1 = checked;
List raw2 = backing;
```

- Can `raw1.add(10)` add the integer to backing?
- Can `raw2.add(10)` add the integer to backing?

**Answer:** `raw1` calls through the checked wrapper so it throws `ClassCastException`; `raw2` calls backing directly so it can add the integer. When reading the wrong-type element through `checked`, code may fail at the compiler-inserted cast.

### Exercise 2. Nested generics

You create a `checkedCollection` for `Collection<List<String>>` using `List.class`. Will a `List<Integer>` element be accepted?

**Answer:** It can be accepted because the token only validates that the element is a `List` object. To check every element inside the list, a separate validator or an abstraction with deep checking is needed.

### Exercise 3. What does a map check?

With `checkedMap(map, String.class, Number.class)`:

- Is key `"attempts"`, value `Integer.valueOf(3)` valid?
- Is key `"attempts"`, value `"three"` valid?
- Is key `Integer.valueOf(1)`, value `3` valid?

**Answer:** The first pair is valid; the second pair has an invalid value; the third pair has an invalid key. `Number.class` accepts subtypes such as `Integer` and `Double`.

### Exercise 4. How does checked differ from unmodifiable?

Does a `checkedList` allow `add("new")`? Does an `unmodifiableList` allow that operation through the view?

**Answer:** A checked list allows adding if the element has the right type and backing allows it. An unmodifiable view rejects every modification operation through the view with `UnsupportedOperationException`.

### Exercise 5. Pre-existing wrong-type data

A backing list already contains an `Integer` inserted by a raw alias before creating the checked wrapper. Does creating `checkedList(backing, String.class)` automatically remove that element?

**Answer:** No. You must iterate and validate/convert the data, creating a new valid collection if needed; a wrapper is not a data-cleansing tool.

### Exercise 6. Choosing the right API

A legacy plugin sends arbitrary objects, but the new module only wants to store `List<String>`. Should you only wrap with `checkedList` or are there additional steps?

**Answer:** A checked wrapper is a useful safeguard for additions through the wrapper, yet it only checks the runtime class and does not automatically convert objects into Strings. Validate each object, convert according to the schema if needed, and create a new typed list; afterward, a checked view can be wrapped at any remaining raw boundary.

## 12. Checklist for use in modern Java applications

Before introducing a checked wrapper into code:

1. **Identify the boundary:** Which API or module might send raw/unchecked data?
2. **Choose the right interface:** collection, list, set, queue, deque, or map/sorted map?
3. **Choose the type token:** Can the class token accurately represent the runtime class to accept?
4. **Distinguish nested generics:** Is it necessary to validate `List<String>` deeper than just `List`?
5. **Manage aliases:** Does anyone hold the backing collection and can they write directly?
6. **Check pre-existing data:** Could backing already be polluted with wrong-type data before wrapping?
7. **Define nullability:** Does backing allow null or should business logic reject it?
8. **Choose mutation policy:** checked, unmodifiable, synchronized, or a combination?
9. **Synchronization:** If multithreaded, do all access paths use the same synchronization mechanism?
10. **Test raw boundaries:** Try inserting wrong types through a raw view of the wrapper and through a backing alias to verify the boundary.
11. **Keep generics in new code:** Do not replace compile-time checks with raw types just because a checked wrapper exists.
12. **Review when removing legacy:** Once no raw callers remain, the wrapper can be removed to keep a cleaner generic API.

## 13. References

- [Java SE 25 API — `java.util.Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `checkedCollection`, `checkedList`, `checkedSet`, `checkedQueue`, `checkedMap`, and variants.
- [Java SE 25 API — `Collection`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): contract for addition, removal, and collection views.
- [Java SE 25 API — `Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): contract for keys, values, entries, and views.
- [Java Language Specification 4.6 — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): why generic arguments are not fully preserved as runtime types.
- [Java Language Specification 4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): limits of types checkable at runtime.

**Key takeaway:** `Collections.checked...` creates a dynamically type-checked view for write operations **going through the wrapper**. It is useful when connecting modern generic code with raw/legacy APIs. The wrapper does not copy, does not clean old data, does not stop aliases from writing directly to backing, and does not deeply check erased generic arguments. Keep compile-time generics, place checked wrappers at the right boundaries, and manage ownership of the backing collection.
