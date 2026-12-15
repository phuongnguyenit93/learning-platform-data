# Mutable Components Can Change `equals` and `hashCode`

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records automatically generate `equals(Object)` and `hashCode()` based on record components. Component fields are `final`, yet that only fixes the **reference stored in the field**. If that reference points to a mutable object, the internal state of that object can still change after the record is created.

When a component type defines `equals` and `hashCode` based on mutable state, those mutations can cause the record's equality result and hash code to change accordingly. This is a significant risk when using records as `HashMap` keys, `HashSet` elements, or sharing them across different parts of an application.

## 1. A `final` Field Does Not Mean Deeply Immutable Data

Example:

```java
import java.util.ArrayList;
import java.util.List;

record SearchCriteria(List<String> tags) {}

List<String> source = new ArrayList<>(List.of("java"));
SearchCriteria criteria = new SearchCriteria(source);

System.out.println(criteria.tags()); // [java]

source.add("records");
System.out.println(criteria.tags()); // [java, records]
```

The `tags` field of the record cannot be reassigned after initialization. However, `tags` holds a reference to a mutable `ArrayList`. The statement `source.add("records")` mutates the very list the record is referencing.

Distinguish between:

- **Reference immutability:** the reference stored in the field cannot be reassigned to another object.
- **Object mutability:** the object pointed to by the reference can change its state.
- **Deep immutability:** the state of all data reachable through the object cannot be modified from outside.

Records guarantee that component fields are `final`; they do not automatically guarantee deep immutability for the object graph referenced by components.

## 2. Why Can a Record's `equals` Change with Its Components?

For reference-type components, a record's default `equals` uses semantics equivalent to `Objects.equals`. If a component is a `List`, comparison relies on `List.equals`, meaning element contents and order.

```java
import java.util.ArrayList;
import java.util.List;

record SearchCriteria(List<String> tags) {}

List<String> mutableTags = new ArrayList<>(List.of("java"));
SearchCriteria current = new SearchCriteria(mutableTags);
SearchCriteria expected = new SearchCriteria(List.of("java"));

System.out.println(current.equals(expected)); // true

mutableTags.add("records");
System.out.println(current.equals(expected)); // false
```

Initially both lists had the same elements, so the two records were equal. After the list was mutated, `current`'s component gained an element while `expected`'s component remained unchanged. The `equals` result therefore changed.

This does not mean every internal mutation of every component changes `equals`. The outcome depends on the contract of the component type:

- `List` compares contents, so adding/removing/changing elements can change equality.
- A mutable class implementing `equals` based on mutable fields can also cause equality to change.
- A class using identity equality like default `Object` may keep the same `equals` result when internal state changes, because its equality does not depend on that state.

Thus, when evaluating a record, inspect how the component implements `equals`, not only whether the component is mutable.

## 3. Why Can `hashCode` Change with Components?

A record's default `hashCode` is derived from its components. For reference components, the component's hash code is obtained via that object's own `hashCode` semantics. `List.hashCode` depends on elements and element order, so adding or removing elements can cause the record's hash code to change.

```java
import java.util.ArrayList;
import java.util.List;

record SearchCriteria(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("java"));
SearchCriteria criteria = new SearchCriteria(tags);

int hashBefore = criteria.hashCode();
tags.add("records");
int hashAfter = criteria.hashCode();

System.out.println(hashBefore == hashAfter); // false for this sample data
```

The `Object.hashCode` contract requires the hash code to remain consistent when information used in `equals` does not change. If state participating in `equals` has changed, the hash code may change as well. There is no requirement that every mutation must produce a different hash code: collisions or identical hashes can still occur.

For a component using identity-based `equals`/`hashCode`, mutating contents may not alter the hash code. For instance, Java arrays do not override `Object.hashCode`; a default record holding an array uses the array's identity hash code, not an element-based hash code. Distinguish this case from `List` or classes with state-based hashing.

## 4. Pitfalls When Using Records as `HashMap` Keys or `HashSet` Elements

Hash collections organize elements based on the hash code at insertion time. During lookup, they compute the hash of the current key to locate the bucket to check, then use `equals` to compare.

Example:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

record SearchCriteria(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("java"));
SearchCriteria key = new SearchCriteria(tags);

Set<SearchCriteria> criteriaSet = new HashSet<>();
criteriaSet.add(key);

tags.add("records"); // Mutates data participating in hashCode.

System.out.println(criteriaSet.contains(key)); // May be false
```

On insertion, `HashSet` stored the element using the hash code when the list only contained `"java"`. Afterward the list mutated, so `key.hashCode()` is recomputed from the new state. If the new hash differs from the stored hash, lookup may fail to find the old entry, even when passing the exact same `key` instance.

The entry has not necessarily disappeared from the collection: iterating over the collection may still show the object. The problem is that the internal slot was organized according to the old hash state, while the lookup uses the new hash state. `HashMap` can suffer the exact same issue when a key contains mutable components.

Practical rule: **do not mutate information participating in `equals`/`hashCode` of a key while that key resides in a hash collection**.

## 5. Defensive Copying with `List.copyOf`

For a component that is a list containing immutable elements like `String`, you can take a structural snapshot in the compact constructor:

```java
import java.util.List;

record SearchCriteria(List<String> tags) {
    SearchCriteria {
        tags = List.copyOf(tags);
    }
}
```

`List.copyOf` creates a list unmodifiable through the `List` API that does not reflect subsequent structural changes to the input collection. Example:

```java
import java.util.ArrayList;
import java.util.List;

record SearchCriteria(List<String> tags) {
    SearchCriteria {
        tags = List.copyOf(tags);
    }
}

List<String> source = new ArrayList<>(List.of("java"));
SearchCriteria criteria = new SearchCriteria(source);

source.add("records");
System.out.println(criteria.tags()); // [java]

// criteria.tags().add("streams"); // UnsupportedOperationException
```

The default accessor returns that unmodifiable list, so callers cannot add or remove elements through the accessor. This works well because `String` is immutable.

Notes:

- `List.copyOf` does not allow `null` elements; an input containing `null` throws `NullPointerException`.
- It is a *shallow copy* of the collection structure.
- If elements are mutable objects, element state can still change.
- `Set.copyOf` and `Map.copyOf` likewise create unmodifiable collections, yet do not automatically deep-copy elements or keys/values.

Do not confuse a snapshot with an unmodifiable view. `Collections.unmodifiableList(source)` only blocks mutations through the wrapper; if other code still holds `source` and modifies the underlying list, the wrapper reflects those changes. For a snapshot, copy the data first or use `List.copyOf`.

## 6. Shallow Copies Do Not Protect Mutable Elements

The following example can still alter equality results even though the list has been copied and cannot have elements added or removed:

```java
import java.util.List;
import java.util.Objects;

final class MutableTag {
    private String name;

    MutableTag(String name) {
        this.name = Objects.requireNonNull(name);
    }

    String name() {
        return name;
    }

    void rename(String newName) {
        name = Objects.requireNonNull(newName);
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableTag that
            && name.equals(that.name);
    }

    @Override
    public int hashCode() {
        return name.hashCode();
    }
}

record TaggedItems(List<MutableTag> tags) {
    TaggedItems {
        tags = List.copyOf(tags);
    }
}

MutableTag tag = new MutableTag("java");
TaggedItems items = new TaggedItems(List.of(tag));
TaggedItems expected =
    new TaggedItems(List.of(new MutableTag("java")));

System.out.println(items.equals(expected)); // true

tag.rename("records");
System.out.println(items.equals(expected)); // false
```

`List.copyOf` prevented structural mutation of the list, yet both lists still hold references to `MutableTag` objects. When `tag.rename` changes the `name` field, `MutableTag.equals` and `MutableTag.hashCode` change accordingly; the record holding the list is affected as well.

## 7. Deep Copy or Convert to Immutable Components

When a component contains mutable objects, there are two common approaches:

1. Convert the data to an immutable type representing the value to be stored.
2. Create a deep copy tailored to the data model, both when receiving input and when returning output.

The next example continues using `MutableTag` from the previous section and converts mutable tags into a record holding only `String`:

```java
import java.util.ArrayList;
import java.util.List;

record Tag(String name) {}
record TaggedItems(List<Tag> tags) {
    TaggedItems {
        tags = List.copyOf(tags);
    }
}

List<MutableTag> mutableTags =
    new ArrayList<>(List.of(new MutableTag("java")));

List<Tag> snapshot = mutableTags.stream()
    .map(tag -> new Tag(tag.name()))
    .toList();

TaggedItems items = new TaggedItems(snapshot);
mutableTags.get(0).rename("records");

System.out.println(items.tags()); // [Tag[name=java]]
```

`Tag` is a record holding `String`, so the snapshotted data state is unaffected when the original `MutableTag` object changes. `Stream.toList()` has existed since Java 16 and returns an unmodifiable list; the constructor still uses `List.copyOf` to make the record's contract explicit.

If the original mutable type must be retained, write a deep-copy function for each object kind. There is no single generic deep-clone operation safe for every object graph: you must decide how to handle shared references, cycles, immutable types, non-copyable objects, and preserved identity relationships.

## 8. Array Components and the Default Semantics Exception

Java arrays are mutable, yet default records do not compare arrays by content. Arrays inherit `Object.equals` and `Object.hashCode`, so two records holding the same array reference remain equal even if array contents mutate; two arrays with different references remain unequal even if they hold the same elements.

```java
record ArrayHolder(int[] values) {}

int[] data = {1, 2};
ArrayHolder first = new ArrayHolder(data);
ArrayHolder second = new ArrayHolder(data);

System.out.println(first.equals(second)); // true: same array reference

data[0] = 99;
System.out.println(first.equals(second)); // true
```

In this case, content mutation does not change default equality because the component is compared by array identity. However, if the record overrides `equals`/`hashCode` to use content-based `Arrays.equals`/`Arrays.hashCode`, mutating the array will affect both methods. Defensive copying in the constructor and accessor is then required; for nested arrays, consider deep copying.

## 9. Mutable Components Do Not Always Change the Hash

Do not conclude that any mutable component guarantees a record's `hashCode` will change upon every mutation. The effect depends on how the component defines `equals` and `hashCode`:

| Component type | Default behavior | Can internal mutation affect the record? |
| --- | --- | --- |
| `ArrayList` | Equality and hash based on elements/order | Yes. Adding, removing, or changing elements can alter results. |
| Custom class with `equals`/`hashCode` on mutable fields | Based on the state of those fields | Yes. Mutating fields participating in both methods can alter equality/hash. |
| Java array | Identity-based `Object.equals`/`Object.hashCode` | Changing elements does not alter the array's default equality/hash. |
| Class not overriding `equals`/`hashCode` | Based on instance identity | Mutating state does not alter default equality/hash. |
| Nested record with mutable component | Based on the nested record's components | Potentially, if inner components use mutable-state equality/hash. |

What must be protected is **the state actually used by the `equals`/`hashCode` contract**. An object may be mutable without its hash changing; conversely, a mutable list can cause the hash code to change even though the record's reference field remains `final`.

## 10. Overriding `equals` and `hashCode` Does Not Automatically Solve Mutability

You can customize these two methods to define equality per business requirements, yet if the implementation still reads mutable data directly, results can still change after record creation.

Example:

```java
record MutableKey(List<String> values) {
    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof MutableKey that
                && values.equals(that.values));
    }

    @Override
    public int hashCode() {
        return values.hashCode();
    }
}
```

Both methods above still depend on the current state of `values`. To keep values stable, protect the component in the constructor and do not expose mutable references via the accessor. Additionally, any pair of records equal under `equals` must have the same `hashCode`.

When customizing a record's `equals`, you must also preserve the record copy invariant: creating a new record by passing the results of the old record's accessors to the canonical constructor must yield a record equal to the old record under `equals`. Designing immutable components and explicit snapshots makes meeting this requirement much easier.

## 11. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Because components are `final`, object contents cannot change. | **False** | `final` only fixes the reference in the field. |
| Mutating a `List` component can change a record's `equals`. | **True** | `List.equals` is based on content and order. |
| Every mutation of every component changes `hashCode`. | **False** | Depends on the component type's `hashCode` semantics. |
| `List.copyOf` makes a deep copy of all elements. | **False** | It protects list structure, not deep-copying inner objects. |
| Mutable keys can break lookups in `HashMap`/`HashSet`. | **True** | Current hash may differ from the hash at insertion time. |
| Mutating array contents always changes a default record's hash. | **False** | Arrays use identity hashing by default. |
| Overriding `equals` is enough; no need to worry about `hashCode`. | **False** | The two methods must be consistent. |

## 12. Checklist for Designing Records with Mutable Components

1. Is the component mutable, and which of its fields participate in `equals`/`hashCode`?
2. Can the component be replaced with an immutable type such as `String`, an immutable nested record, or `java.time` types?
3. If using collections, is the structure snapshotted with `List.copyOf`, `Set.copyOf`, or `Map.copyOf`?
4. Are elements inside the collection mutable? Do they need to be converted to immutable snapshots or deep-copied?
5. If a component is an array, is equality required by identity or by content?
6. Will the record be used as a `HashMap` key or `HashSet` element after creation?
7. Does the accessor expose an internal mutable reference to callers?
8. If customizing `equals`/`hashCode`, are both methods consistent and preserving the record copy invariant?

**Key Takeaway:** Records fix component references, not automatically freezing referenced objects. When components implement `equals`/`hashCode` over mutable state, state mutations can alter the record's equality and hash code, causing bugs when used as hash collection keys. Choose immutable components or create snapshots/defensive copies suited to your data structure.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, `equals`, `hashCode`, and copy invariant contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.util.List.copyOf`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)).
- [Java SE 26 API — `java.util.Collection`, collection equality and hash contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collection.html).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
