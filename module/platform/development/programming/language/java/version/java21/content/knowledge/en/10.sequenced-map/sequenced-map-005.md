# `putFirst`, `putLast`, and Repositioning Entries

## 1. Role of `putFirst` and `putLast`

Java 21 introduces `SequencedMap` to represent maps with a well-defined **encounter order** (iteration order). Alongside operations for reading first/last entries such as `firstEntry()` and `lastEntry()`, this interface provides two methods to explicitly place a mapping at the beginning or end of the order:

- `putFirst(key, value)`: inserts or updates the mapping and places the entry at the beginning of the encounter order.
- `putLast(key, value)`: inserts or updates the mapping and places the entry at the end of the encounter order.

Both methods have a `void` return type. They focus on positioning the entry in the map, unlike `Map.put()`, which returns the previous value of the key if present.

Example with `LinkedHashMap`:

```java
SequencedMap<String, Integer> scores = new LinkedHashMap<>();

scores.putLast("An", 8);
scores.putLast("Binh", 9);
scores.putLast("Chi", 10);

System.out.println(scores);
// {An=8, Binh=9, Chi=10}

scores.putFirst("Chi", 11);
System.out.println(scores);
// {Chi=11, An=8, Binh=9}

scores.putLast("An", 12);
System.out.println(scores);
// {Chi=11, Binh=9, An=12}
```

The first calls insert three new keys. The `putFirst("Chi", 11)` call updates the value of key `Chi` and moves that entry to the front. Then `putLast("An", 12)` updates the value of `An` and moves this entry to the end. The map still has only one entry per key.

## 2. What Happens When the Key Already Exists?

`putFirst` and `putLast` handle both situations:

1. **Key does not exist yet**: creates a new mapping and places it at the requested position.
2. **Key already exists**: replaces the old value with the new value and repositions the existing mapping at the beginning or end of the encounter order.

Example:

```java
SequencedMap<String, String> cache = new LinkedHashMap<>();
cache.putLast("A", "value-A");
cache.putLast("B", "value-B");
cache.putLast("C", "value-C");

cache.putFirst("B", "updated-B");

System.out.println(cache);
// {B=updated-B, A=value-A, C=value-C}
```

Key `B` is not added a second time. The old mapping is updated and the entry is moved to the beginning. This is useful when you need to mark an entry as important, move an item to the top of a priority list, or place a mapping at the last position without manually removing and reinserting it.

If the key is already at the corresponding first/last position, calling the respective method still updates the value according to map rules; the observed order remains at that position.

## 3. Differences Between `put`, `putFirst`, and `putLast`

`Map.put()` updates or inserts a mapping according to the implementation's ordering policy. It does not offer a request to position the entry at the beginning/end. The two new methods on `SequencedMap` express that intent explicitly.

```java
SequencedMap<String, Integer> map = new LinkedHashMap<>();
map.put("A", 1);
map.put("B", 2);
map.put("C", 3);

map.put("A", 10);       // Updates value; does not move A in insertion-order mode
System.out.println(map); // {A=10, B=2, C=3}

map.putFirst("C", 30);  // Updates and moves C to the front
System.out.println(map); // {C=30, A=10, B=2}

map.putLast("A", 100);  // Updates and moves A to the back
System.out.println(map); // {C=30, B=2, A=100}
```

In this example, `LinkedHashMap` uses the default insertion-order mode. If you create a `LinkedHashMap` in access-order mode, entry access operations can change the encounter order according to the access policy. When using that mode, keep in mind that subsequent reads or updates may alter the order after positioning an entry.

| Method | Adding a new key | Existing key | Primary purpose |
|---|---|---|---|
| `put(key, value)` | Inserts according to map policy | Updates mapping according to map policy | Insert or update a mapping |
| `putFirst(key, value)` | Inserts at the beginning | Updates and places entry at the beginning | Move entry to the start of the encounter order |
| `putLast(key, value)` | Inserts at the end | Updates and places entry at the end | Move entry to the end of the encounter order |

There is no need to call `remove(key)` before calling `putFirst` or `putLast`. These methods already handle the existing-key case and perform the entry repositioning.

## 4. Using with `LinkedHashMap`

`LinkedHashMap` is a common implementation of `SequencedMap`. It maintains encounter order and supports `putFirst` and `putLast`.

```java
SequencedMap<String, String> navigation = new LinkedHashMap<>();

navigation.putLast("home", "/");
navigation.putLast("products", "/products");
navigation.putLast("orders", "/orders");

// Move pinned page to the front.
navigation.putFirst("support", "/support");

// Move recently visited page to the end.
navigation.putLast("profile", "/profile");

System.out.println(navigation.keySet());
// [support, home, products, orders, profile]
```

This is a way to represent a menu with a custom order, a list of priority items, or a mapping list whose order is controlled by the application. When order is part of the business logic, `SequencedMap` expresses intent more clearly than rebuilding the entire map.

### 4.1. `LinkedHashMap` in Access-Order Mode

`LinkedHashMap` can be created in insertion-order or access-order mode. In access-order mode, iteration order reflects the most recent access: certain operations such as `get` can move the accessed entry to the end of the encounter order.

```java
SequencedMap<String, Integer> lru =
        new LinkedHashMap<>(16, 0.75f, true);

lru.put("A", 1);
lru.put("B", 2);
lru.put("C", 3);

lru.get("A");
System.out.println(lru.keySet());
// [B, C, A]

lru.putFirst("C", 30);
System.out.println(lru.keySet());
// [C, B, A]
```

`putFirst` and `putLast` allow placing an entry at the beginning or end explicitly. However, with an access-order map, subsequent access operations can still alter the encounter order according to the LRU policy. Therefore, when using `LinkedHashMap` as a cache, distinguish explicit positioning operations from order changes caused by accesses.

## 5. `putFirst` and `putLast` on a Reversed View

`SequencedMap.reversed()` returns a view whose encounter order is the reverse of the original map. This is a view connected to the backing map, not an independent copy.

```java
SequencedMap<String, Integer> original = new LinkedHashMap<>();
original.putLast("A", 1);
original.putLast("B", 2);
original.putLast("C", 3);

SequencedMap<String, Integer> reversed = original.reversed();
System.out.println(reversed.keySet()); // [C, B, A]

reversed.putFirst("B", 20);
System.out.println(reversed.keySet()); // [B, C, A]
System.out.println(original.keySet()); // [A, C, B]
System.out.println(original.get("B")); // 20
```

`putFirst` on the reversed view places the entry at the beginning of the reversed order, corresponding to the end of the original map's order. Because the view and the original map reflect the same mappings, the updated value is also visible from both sides.

Similarly:

- `reversed.putFirst(key, value)` corresponds to `original.putLast(key, value)`.
- `reversed.putLast(key, value)` corresponds to `original.putFirst(key, value)`.

This rule helps process order from the reverse perspective without having to reverse the map manually or copy data.

## 6. Why Does `SortedMap` Not Support `putFirst` and `putLast`?

`SortedMap` and `SortedSet` determine order based on natural ordering or a comparator. An entry's position is decided by its key, not by a caller's request to insert at the beginning or end.

In Java 21, `SortedMap` is also a `SequencedMap`, but `putFirst` and `putLast` are not supported. Calling these methods on `TreeMap` throws `UnsupportedOperationException`:

```java
SequencedMap<String, Integer> sorted = new TreeMap<>();
sorted.put("B", 2);
sorted.put("A", 1);

System.out.println(sorted.keySet()); // [A, B]

sorted.putFirst("C", 3); // UnsupportedOperationException
```

`TreeMap` still supports `put`, `remove`, `firstEntry`, and `lastEntry`. It rejects methods that ask the caller to control entry placement because that conflicts with the order determined by the comparator.

If business logic needs an order customized by operations, choose a supporting implementation such as `LinkedHashMap`. If you need ordering sorted by key, use `TreeMap` and let the comparator determine the position.

## 7. Unsupported Cases or Invalid Inputs

`putFirst` and `putLast` are map-mutating operations. Outcomes depend on the implementation and the map's constraints.

| Situation | Possible outcome |
|---|---|
| Map supports reordering, such as `LinkedHashMap` | Mapping is inserted/updated and placed at the beginning/end |
| Map does not support positioning operations, such as `TreeMap` | `UnsupportedOperationException` |
| Map does not allow `null` keys, but caller passes a `null` key | `NullPointerException` |
| Map does not allow `null` values, but caller passes a `null` value | `NullPointerException` |
| Key is incompatible with the map's type or comparator | May throw `ClassCastException` |
| Map is an unmodifiable map or unmodifiable sequenced view | `UnsupportedOperationException` |

You should not catch `UnsupportedOperationException` and ignore it. If entry positioning is a mandatory requirement, choose a supporting implementation from the start or let the exception propagate so the caller handles it properly.

## 8. Combining with an Unmodifiable `SequencedMap`

Java 21 provides `Collections.unmodifiableSequencedMap(map)` to create a view that disallows modifying mappings through that view. Operations such as `put`, `putFirst`, `putLast`, `remove`, `pollFirstEntry`, and `pollLastEntry` are all disallowed through this wrapper.

```java
SequencedMap<String, Integer> source = new LinkedHashMap<>();
source.putLast("A", 1);
source.putLast("B", 2);

SequencedMap<String, Integer> readOnly =
        Collections.unmodifiableSequencedMap(source);

System.out.println(readOnly.firstEntry()); // A=1
readOnly.putFirst("C", 3);                // UnsupportedOperationException
```

This is an unmodifiable view. If code still holds a reference to `source`, direct modifications on `source` can be observed through `readOnly`. The wrapper prevents modification through the view; it does not make the backing map immutable.

If you need to create a new independently modifiable map, make a copy:

```java
SequencedMap<String, Integer> copy = new LinkedHashMap<>(source);
copy.putFirst("C", 3);
```

`LinkedHashMap`'s constructor copies mappings from the source map in the source's encounter order. The copy can then be repositioned without modifying the original map.

## 9. When Should You Use `putFirst` and `putLast`?

Both methods are appropriate when encounter order has business meaning and the application needs to change an entry's position directly:

- Moving a pinned item to the top of a menu or navigation list.
- Appending a new entry to the end of an operation history.
- Updating an existing key while moving it to the beginning or end of a list.
- Managing priority order in an insertion-order map.
- Working with a reversed view while still operating from the current perspective.

Do not use `putFirst` or `putLast` when the order must be determined by a comparator, or when the map only provides read access. In those cases, choose `TreeMap`, an unmodifiable map, or an API aligned with the data contract.

Before calling the method, verify:

1. Does the actual map type support entry positioning?
2. Does the key already exist, and if so, is updating its value intentional?
3. Is the order insertion-order, access-order, or sorted-order?
4. Are you operating on the original map or a reversed view?
5. Does the map permit null keys/values and allow modification?

## 10. Official References

- [Java SE 21 API — `SequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedMap.html): contract of `putFirst`, `putLast`, reversed views, and sequenced views.
- [Java SE 21 API — `LinkedHashMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/LinkedHashMap.html): support for entry positioning, insertion-order, and access-order.
- [Java SE 21 API — `SortedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedMap.html): comparator ordering and limitations of first/last operations.
- [Java SE 21 API — `TreeMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeMap.html): sorted map implementation and unsupported operations.
- [Java SE 21 API — `Collections.unmodifiableSequencedMap`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Collections.html#unmodifiableSequencedMap(java.util.SequencedMap)): creates a view that disallows modifying a sequenced map.
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431): design goals and sequenced interfaces added in Java 21.

`putFirst` and `putLast` let you control the encounter order of mappings without removing and re-adding in multiple steps. Keep in mind that an existing key is updated and repositioned; this capability depends on the implementation. `LinkedHashMap` supports the operations, whereas `TreeMap` and unmodifiable sequenced maps reject them because their ordering or contract does not allow changing positions at the caller's request.
