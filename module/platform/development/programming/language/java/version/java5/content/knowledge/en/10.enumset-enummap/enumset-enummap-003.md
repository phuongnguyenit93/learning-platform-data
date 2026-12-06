# Copying and Complementing EnumSets

## 1. Context and Objectives

`EnumSet<E>` is a representation of a set of values from **a single `enum` type**. This API appeared in Java 5 and remains an appropriate choice in modern Java when you need permission sets, state sets, operation groups, or options defined by an `enum`. Unlike a general `Set`, `EnumSet` knows **all valid values** of its element type, so it directly supports two important operations:

- **Copying** with `EnumSet.copyOf(...)`: creates an independent set with the same elements as the source set.
- **Complementing** with `EnumSet.complementOf(...)`: creates a set containing every constant of the `enum` type **not present in the source set**.

The two operations often go together: taking a copy before modifying a selection list, finding missing states, or computing the remainder of a selected set.

After this lesson, the learner will be able to:

1. Use `copyOf` to copy an `EnumSet` without accidentally modifying the original data.
2. Understand the difference between the two overloads `copyOf(EnumSet)` and `copyOf(Collection)`, especially when the source is empty.
3. Determine the exact “universal set” used by `complementOf`.
4. Compute the complement within a business subset using `removeAll` when `complementOf` is not appropriate.
5. Avoid mistakes regarding mutable data, access permissions, and changes to the list of enum constants.

## 2. The Universal Set of an Enum Type

Suppose an application manages the following actions:

```java
enum Action {
    READ,
    CREATE,
    UPDATE,
    DELETE
}
```

The **universal set** of `Action` is:

```text
U = { READ, CREATE, UPDATE, DELETE }
```

`EnumSet.allOf(Action.class)` creates a set containing all of `U`; `EnumSet.noneOf(Action.class)` creates an empty set while still knowing the element type is `Action`.

```java
import java.util.EnumSet;

EnumSet<Action> allActions = EnumSet.allOf(Action.class);
EnumSet<Action> noActions = EnumSet.noneOf(Action.class);
EnumSet<Action> selected = EnumSet.of(Action.READ, Action.UPDATE);

System.out.println(allActions); // [READ, CREATE, UPDATE, DELETE]
System.out.println(noActions);   // []
System.out.println(selected);    // [READ, UPDATE]
```

`EnumSet` does not contain `null` values, has no duplicate elements, and iterates in the order in which the constants are declared in the `enum`. The display order here does not reflect the insertion order into the set; it reflects the declaration order `READ`, `CREATE`, `UPDATE`, `DELETE`.

The universal set `U` is the starting point for understanding the complement: **the complement depends on all constants of the enum type**, not just the constants the application considers currently allowed.

## 3. Copying an `EnumSet` with `copyOf`

### 3.1. An Independent Copy of the Original Set

```java
import java.util.EnumSet;

EnumSet<Action> original = EnumSet.of(Action.READ, Action.UPDATE);
EnumSet<Action> copy = EnumSet.copyOf(original);

copy.add(Action.CREATE);
copy.remove(Action.READ);

System.out.println(original); // [READ, UPDATE]
System.out.println(copy);     // [CREATE, UPDATE]
```

`copy` and `original` are two independent set objects:

- Adding/removing elements from `copy` **does not modify** `original`.
- The copy has the same element type and the same elements at the time of copying.
- The elements are `enum` constants, which already have a unique identity per constant; there is no need to deep-copy each constant.
- Both sets remain **mutable**. Copying is not synonymous with creating an immutable set.

If you only assign the reference, there is **no** copy:

```java
EnumSet<Action> original = EnumSet.of(Action.READ);
EnumSet<Action> alias = original;

alias.add(Action.DELETE);
System.out.println(original); // [READ, DELETE]
```

Because `alias` and `original` point to the same set, changes through either variable affect the single object. Choose `EnumSet.copyOf(original)` if you want to keep the source set intact.

### 3.2. Two Forms of `copyOf` and Their Difference When the Source Is Empty

`EnumSet` provides two overloads:

```java
static <E extends Enum<E>> EnumSet<E> copyOf(EnumSet<E> source)
static <E extends Enum<E>> EnumSet<E> copyOf(Collection<E> source)
```

These are **illustrative signatures** for the two `static` methods of `EnumSet`. Both return a new `EnumSet`; the difference is the ability to know the `enum` type of an empty source set.

| Source | `EnumSet.copyOf(source)` | Reason |
| --- | --- | --- |
| Non-empty `EnumSet` | Succeeds | Copies the set and element type. |
| `EnumSet.noneOf(Action.class)` | Succeeds, empty result | `EnumSet` still stores enum type information when empty. |
| Non-empty `Collection<Action>`, not an `EnumSet` | Succeeds | Enum type is inferred from elements in the source. |
| Empty `Collection<Action>`, not an `EnumSet` | Throws `IllegalArgumentException` | Cannot infer the enum class from elements because there are no elements. |

Example:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

EnumSet<Action> emptyEnumSet = EnumSet.noneOf(Action.class);
EnumSet<Action> emptyCopy = EnumSet.copyOf(emptyEnumSet);
System.out.println(emptyCopy.isEmpty()); // true

Set<Action> ordinaryEmptySet = Collections.emptySet();
// EnumSet.copyOf(ordinaryEmptySet);
// Dòng trên biên dịch được nhưng ném IllegalArgumentException lúc chạy.
```

One useful detail: the `copyOf(Collection)` overload also recognizes when **the actual source object is an `EnumSet`**. So if a variable has static type `Collection<Action>` but holds an empty `EnumSet`, the call still copies successfully:

```java
import java.util.Collection;
import java.util.EnumSet;

Collection<Action> emptySource = EnumSet.noneOf(Action.class);
EnumSet<Action> result = EnumSet.copyOf(emptySource);
System.out.println(result); // []
```

**Rule:** do not blindly use `EnumSet.copyOf(collection)` if `collection` might be an ordinary collection that is currently empty.

### 3.3. Copying Safely from a Potentially Empty `Collection`

When the `enum` type is known in advance, you can always create a properly typed empty set and then add the elements:

```java
import java.util.Collection;
import java.util.EnumSet;

public final class ActionSets {
    private ActionSets() {
    }

    public static EnumSet<Action> copyFrom(Collection<Action> source) {
        EnumSet<Action> result = EnumSet.noneOf(Action.class);
        result.addAll(source);
        return result;
    }
}
```

For example, `copyFrom(Collections.<Action>emptySet())` returns an empty `EnumSet<Action>`, without throwing an error due to being unable to infer the type. The method requires `source` to be non-`null` and all elements to be valid `Action` values; if the source contains `null`, `EnumSet` does not accept that element.

For a utility usable across multiple enum types, you can pass the enum class explicitly:

```java
import java.util.Collection;
import java.util.EnumSet;

public static <E extends Enum<E>> EnumSet<E> copyAs(
        Class<E> enumType, Collection<? extends E> source) {
    EnumSet<E> result = EnumSet.noneOf(enumType);
    result.addAll(source);
    return result;
}
```

The snippet above illustrates **a method placed inside a class**. The `Class<E>` type makes it possible to create a properly typed set even when `source` is empty. This is a useful pattern for libraries that process general selection lists.

## 4. Taking the Complement with `EnumSet.complementOf`

Given a set `A` containing some constants of enum type `E`, `EnumSet.complementOf(A)` returns the set `U \ A`, where `U` is the set consisting of **every constant declared in `E`**.

```java
import java.util.EnumSet;

EnumSet<Action> selected = EnumSet.of(Action.READ, Action.UPDATE);
EnumSet<Action> notSelected = EnumSet.complementOf(selected);

System.out.println(selected);    // [READ, UPDATE]
System.out.println(notSelected); // [CREATE, DELETE]
```

The complement has the following properties:

1. `selected` remains unchanged; `notSelected` is a new, independent set.
2. The two sets have no elements in common: `A ∩ complement(A) = ∅`.
3. The union of the two sets equals all enum constants: `A ∪ complement(A) = U`.
4. Taking the complement twice yields the **same set of elements** as the original: `complement(complement(A)) = A`.
5. The complement of the empty set is all of `U`; the complement of all of `U` is the empty set.

In particular, `complementOf` requires its parameter to be an **`EnumSet`**, and does not accept an ordinary `Collection`. If the data is in a `Set<Action>` or `List<Action>`, convert it to a properly typed `EnumSet` first.

### 4.1. Two Boundary Cases

```java
EnumSet<Action> empty = EnumSet.noneOf(Action.class);
EnumSet<Action> all = EnumSet.allOf(Action.class);

System.out.println(EnumSet.complementOf(empty));
// [READ, CREATE, UPDATE, DELETE]

System.out.println(EnumSet.complementOf(all));
// []
```

The complement of the empty set does not require guessing the type because `EnumSet.noneOf(Action.class)` has already explicitly specified the universal set.

### 4.2. Copying Before Transitioning Selection State

```java
EnumSet<Action> original = EnumSet.of(Action.READ, Action.CREATE);

EnumSet<Action> updated = EnumSet.copyOf(original);
updated.remove(Action.CREATE);
updated.add(Action.UPDATE);

EnumSet<Action> remaining = EnumSet.complementOf(updated);

System.out.println(original);  // [READ, CREATE]
System.out.println(updated);   // [READ, UPDATE]
System.out.println(remaining); // [CREATE, DELETE]
```

This pattern is suitable when you need to compute a proposed configuration, inspect the result, and only change the real configuration after confirmation. Both `copyOf` and `complementOf` create new results, so they do not modify the input sets.

## 5. Complement Over the Whole Enum Differs from Remaining Items in Business Logic

`complementOf` always takes the complement within **the entire enum type**. This is accurate per the API, but sometimes does not match the scope required by business logic.

Suppose only two actions `READ` and `UPDATE` are granted to a user group. The question “which actions in the granted list has the user not selected yet?” differs from the question “among all `Action` constants, which constants have not been selected?”.

```java
EnumSet<Action> eligible = EnumSet.of(Action.READ, Action.UPDATE);
EnumSet<Action> selected = EnumSet.of(Action.READ);

EnumSet<Action> complement = EnumSet.complementOf(selected);
// [CREATE, UPDATE, DELETE] -- phần bù trên toàn bộ Action

EnumSet<Action> remainingEligible = EnumSet.copyOf(eligible);
remainingEligible.removeAll(selected);
// [UPDATE] -- chỉ phần còn lại trong eligible
```

In set-theoretic terms:

```text
U = { READ, CREATE, UPDATE, DELETE }
eligible = { READ, UPDATE }
selected = { READ }

U \\ selected        = { CREATE, UPDATE, DELETE }
eligible \\ selected = { UPDATE }
```

For authorization logic, computing based on **the set of actually granted permissions** is usually safer and clearer in meaning than taking the complement over all enum constants. If an `EXPORT` constant is later added to `Action`, `complementOf(selected)` will automatically include `EXPORT` when it has not been selected. That result may be right for a UI showing “unselected values”, but **should not be implicitly treated as permissions allowed to be granted**.

### 5.1. Computing the Remainder with a Clear Function

```java
import java.util.EnumSet;

public static EnumSet<Action> remainingWithin(
        EnumSet<Action> allowed, EnumSet<Action> selected) {
    EnumSet<Action> remaining = EnumSet.copyOf(allowed);
    remaining.removeAll(selected);
    return remaining;
}
```

Advantages:

- If `allowed` is empty, the method still returns a valid empty set.
- Neither `allowed` nor `selected` is modified.
- Values not in `allowed` will not appear in the result.

This is the set difference `allowed \ selected`, fundamentally different from `complementOf(selected)` if `allowed` is only a subset of the whole enum.

## 6. Copying to Control Mutability

### 6.1. An `EnumSet` Copy Is Still a Mutable Set

```java
EnumSet<Action> configured = EnumSet.of(Action.READ);
EnumSet<Action> editableCopy = EnumSet.copyOf(configured);
editableCopy.add(Action.CREATE); // Hợp lệ
```

If you must return a result to another component and want it to be read-only, you can return a copy wrapped with `Collections.unmodifiableSet`:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

public static Set<Action> readonlySnapshot(EnumSet<Action> source) {
    return Collections.unmodifiableSet(EnumSet.copyOf(source));
}
```

The result does not allow adding or removing elements via the `Set` API. Because the wrapper is created over **an isolated copy** that is not exposed externally, subsequent changes to `source` also do not alter the returned result.

Distinguish carefully:

| Way of writing | Does modifying `source` show up in the result? | Can the result be modified? |
| --- | --- | --- |
| `Set<Action> alias = source;` | Yes | Yes |
| `EnumSet.copyOf(source)` | No | Yes |
| `Collections.unmodifiableSet(source)` | Yes, because it is a view over the original set | Not through the view |
| `Collections.unmodifiableSet(EnumSet.copyOf(source))` | No | Not through the view |

`EnumSet` **is not automatically synchronized**. A copy is useful to avoid sharing a mutable object; the act of copying from a set being modified concurrently is itself not a guaranteed atomic snapshot operation. If multiple threads need shared reads/writes, organize appropriate synchronization or data handoff.

### 6.2. Do Not Mix Up `EnumSet` and `EnumMap`

`EnumSet<Action>` represents **which actions are present** in the set. `EnumMap<Action, V>` represents **a value associated with each action**, such as a display string or configuration for each action.

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumMap<Action, String> labels = new EnumMap<Action, String>(Action.class);
labels.put(Action.READ, "Xem");
labels.put(Action.CREATE, "Tạo");

EnumSet<Action> labeled = EnumSet.noneOf(Action.class);
labeled.addAll(labels.keySet());

EnumSet<Action> unlabeled = EnumSet.complementOf(labeled);
System.out.println(unlabeled); // [UPDATE, DELETE]
```

In this example, `EnumMap` holds the key–value mapping, while `EnumSet` performs the complement of the key set. There is no `EnumMap.complementOf` API; you must turn the question into **a set of keys** if the goal is to find constants not yet present in the map.

## 7. Common Mistakes

| Situation | Consequence | How to handle |
| --- | --- | --- |
| `EnumSet.copyOf(Collections.emptySet())` | `IllegalArgumentException` because the empty source is not an `EnumSet`. | `noneOf(Action.class)` then `addAll`, or copy a properly typed `EnumSet`. |
| `EnumSet<Action> b = a;` to “copy” | Only creates an alias; modifying `b` also modifies `a`. | Use `EnumSet.copyOf(a)`. |
| Assuming `copyOf` returns an immutable set | The recipient can still `add` or `remove`. | Return `Collections.unmodifiableSet(EnumSet.copyOf(a))` if a read-only copy is needed. |
| `complementOf` on selected permissions and treating the result as valid permissions | May accidentally include enum constants outside the granted scope. | Determine the valid set, then take the difference using `copyOf(allowed)` and `removeAll(selected)`. |
| Assuming the complement stays unchanged when the enum is extended | Adding a new constant changes the universal set `U`. | Re-examine logic relying on the complement when adding constants. |
| Using `complementOf` directly on `List<Action>` or `Set<Action>` | Does not match the API parameter type. | Convert to `EnumSet` in a way that handles empty sources. |
| Sharing a mutable `EnumSet` across multiple threads | Concurrency errors or inconsistent data may occur. | Control data ownership and synchronize when necessary. |

## 8. Synthesis Example: Enabled and Disabled Feature Sets

The example below uses APIs available since Java 5 and remains suitable in modern Java code:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

public class FeatureSelectionDemo {
    enum Feature {
        SEARCH, FILTER, EXPORT, HISTORY
    }

    public static Set<Feature> selectedSnapshot(EnumSet<Feature> selected) {
        return Collections.unmodifiableSet(EnumSet.copyOf(selected));
    }

    public static EnumSet<Feature> notSelected(EnumSet<Feature> selected) {
        return EnumSet.complementOf(selected);
    }

    public static EnumSet<Feature> remainingAvailable(
            EnumSet<Feature> available, EnumSet<Feature> selected) {
        EnumSet<Feature> result = EnumSet.copyOf(available);
        result.removeAll(selected);
        return result;
    }

    public static void main(String[] args) {
        EnumSet<Feature> selected =
                EnumSet.of(Feature.SEARCH, Feature.FILTER);
        EnumSet<Feature> available =
                EnumSet.of(Feature.SEARCH, Feature.FILTER, Feature.EXPORT);

        Set<Feature> snapshot = selectedSnapshot(selected);
        EnumSet<Feature> unselected = notSelected(selected);
        EnumSet<Feature> remaining =
                remainingAvailable(available, selected);

        selected.add(Feature.HISTORY);

        System.out.println(snapshot);   // [SEARCH, FILTER]
        System.out.println(unselected); // [EXPORT, HISTORY]
        System.out.println(remaining);  // [EXPORT]
        System.out.println(selected);   // [SEARCH, FILTER, HISTORY]
    }
}
```

Analysis:

- `snapshot` preserves the selections at the time of copying and does not change when `selected` changes.
- `unselected` is the complement computed **at the time of the call**, consisting of the two initially unselected constants. It also does not automatically update when the original set changes.
- `remaining` takes the difference within the `available` scope, so it does not include `HISTORY` even though that value exists in the full enum.

The example shows three distinct needs: **preserving a point in time**, **computing the full complement**, and **computing the remainder within a business scope**.

## 9. Takeaways to Apply

1. Use `EnumSet.copyOf(enumSet)` when an independent copy is needed; an empty source that is an `EnumSet` is still valid.
2. With an ordinary `Collection` that may be empty, create `EnumSet.noneOf(EnumType.class)` and then `addAll` to avoid type-inference errors.
3. Use `EnumSet.complementOf(set)` when the question is genuinely “which constants in **the entire enum** are not yet in the set?”.
4. Use `EnumSet.copyOf(allowed)` and `removeAll(selected)` when you need “which elements remain in **the valid set**?”.
5. A copy of an `EnumSet` is a copy of **the set**; it does not create a new enum type and is not automatically immutable; use a read-only wrapper if needed.

## References

- [Java SE API: `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) — `noneOf`, `allOf`, `copyOf`, `complementOf`, set properties, exceptions on empty sources.
- [Java SE API: `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html) — how to store values by enum keys, distinct from storing an enum set.
- [Java SE API: `Collections.unmodifiableSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)) — creating a read-only view; combine with a copy when detaching from the source is needed.
