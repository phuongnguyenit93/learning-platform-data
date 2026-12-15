# `null` Rules at the Boundary of Creating Read-Only Collections in Java

*Context: Java 10 — Read-Only Collections. This lesson focuses on APIs and rules that still apply to Java 17+ and modern Java releases. In Java, "unmodifiable collection," "read-only view," and "immutable object" are not strictly synonymous.*

## 1. Most Important Takeaway

When exposing a collection that recipients are not allowed to modify through its interface, treat **`null` validation as part of the data contract right at the collection creation boundary**. Modern factories and copy methods commonly used to publish unmodifiable collections **do not accept `null`**:

~~~java
var names = List.of("An", "Binh");                // No nulls
var roles = Set.of("reader", "writer");           // No nulls
var scores = Map.of("An", 9, "Binh", 8);          // No nulls in keys/values
var publishedNames = List.copyOf(names);        // No nulls
var publishedRoles = Set.copyOf(roles);         // No nulls
var publishedScores = Map.copyOf(scores);       // No nulls in keys/values
~~~

**Remember three groups of rules:**

1. `List.of(...)`, `Set.of(...)`, `Map.of(...)`, and `Map.ofEntries(...)` create unmodifiable collections and **reject `null` elements**; `Map` specifically rejects both `null` **keys** and `null` **values**. They were introduced in Java 9 and remain supported today.
2. `List.copyOf(...)`, `Set.copyOf(...)`, and `Map.copyOf(...)` (Java 10) create unmodifiable results and **reject a `null` input or `null` inside the data** according to each collection type.
3. `Collections.unmodifiableList(...)`, `Collections.unmodifiableSet(...)`, and `Collections.unmodifiableMap(...)` are **views unmodifiable through the view**, and can expose `null` elements/keys/values if the underlying collection contains them. Wrapping with a view **is not equivalent to validating non-null data**.

These rules still apply when using `var`. Local-variable type inference does not change the API's `null`-checking behavior.

## 2. What Is the "Collection Creation Boundary"?

In an application, data typically passes through stages:

~~~text
API / database / configuration / external request
                |
                v
      Input collection (may contain null)
                |
                v
      Validate and normalize per contract
                |
                v
 List.copyOf / Set.copyOf / Map.copyOf
                |
                v
  Published collection for internal usage
~~~

A `List<String>` or `Map<String,Integer>` variable **has no non-null guarantee merely from generic type parameters**. Java allows several implementations to store `null`, such as `ArrayList` and `HashMap`. Therefore, the boundary from external data to state considered valid is the right place to:

- Determine whether `null` is invalid data, a meaningful missing value, or an allowed element.
- Choose a policy: **reject**, **deliberately drop null elements**, or **model missing state with another type**.
- Create the unmodifiable collection using an API with the matching contract.
- Keep errors close to the data source, rather than letting a distant call receive a hard-to-diagnose `NullPointerException`.

Example of an incoming list of names:

~~~java
var incoming = new ArrayList<String>();
incoming.add("An");
incoming.add(null);
incoming.add("Binh");
~~~

This is a **valid** `ArrayList<String>`, yet it does not satisfy the `List.copyOf` contract. When creating a snapshot:

~~~java
// The following line throws NullPointerException at runtime:
var published = List.copyOf(incoming);
~~~

This is not a bug in `var` or generics; `List.copyOf` itself requires the source and every element to be non-`null`.

## 3. Table of Common APIs and `null` Policies

| Collection creation/wrapping API | Accepts `null` in contained data? | Result and notes |
| --- | --- | --- |
| `List.of("a", null)` | **No** | Throws `NullPointerException` |
| `Set.of("a", null)` | **No** | Throws `NullPointerException` |
| `Map.of("a", null)` | **No** | Throws `NullPointerException` due to value |
| `Map.of(null, 1)` | **No** | Throws `NullPointerException` due to key |
| `Map.entry("a", null)` | **No** | Throws `NullPointerException` when creating entry |
| `Map.ofEntries(...)` | **No** | Rejects `null` entries/keys/values |
| `List.copyOf(source)` | **No** | `null` source or element causes `NullPointerException` |
| `Set.copyOf(source)` | **No** | `null` source or element causes `NullPointerException` |
| `Map.copyOf(source)` | **No** | `null` source/key/value causes `NullPointerException` |
| `Collections.unmodifiableList(source)` | **Possibly** | View reflects the underlying collection's data; does not filter `null` |
| `Collections.unmodifiableSet(source)` | **Possibly** | Depends on whether the underlying collection allows `null` |
| `Collections.unmodifiableMap(source)` | **Possibly** | View can expose `null` keys/values from the underlying map |
| `Stream.toList()` (Java 16+) | **Possibly** | Returns an unmodifiable list, yet does not enforce a `null`-ban policy like `List.copyOf` |
| `Collectors.toUnmodifiableList()` (Java 10+) | **No** | Throws `NullPointerException` when a stream element is `null` |
| `Collectors.toUnmodifiableSet()` (Java 10+) | **No** | Throws `NullPointerException` if `null` is encountered |
| `Collectors.toUnmodifiableMap(...)` (Java 10+) | **No** | Throws `NullPointerException` if key mapper or value mapper produces `null` |

Here, "possibly" means **it does not automatically exclude `null` at this boundary**, not that every implementation accepts `null`. With `HashSet` and `HashMap`, `null` can be stored under their respective rules; other implementations may have their own restrictions.

**Note:** `List.of(...)`, `Set.of(...)`, and `Map.of(...)` also have constraints unrelated to `null`: `Set.of` disallows duplicate elements, and `Map.of` disallows duplicate keys. `Set.copyOf` can remove duplicate elements from the source per the set-creation contract. Do not infer duplication rules from `null` rules.

## 4. Complete Example: Handling `null` Before Publishing

The program below compiles with Java 17+ and uses only JDK libraries. It demonstrates `null` cases in `List`, `Set`, and `Map`, the difference between a snapshot and a read-only view, and two stream collectors.

~~~java
// File: CollectionNullBoundaryDemo.java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class CollectionNullBoundaryDemo {
    public static void main(String[] args) {
        var input = new ArrayList<>(Arrays.asList("An", null, "Binh"));
        try {
            List.copyOf(input);
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("List.copyOf rejects null = true");
        }

        var cleaned = input.stream()
                .filter(Objects::nonNull)
                .toList();
        var published = List.copyOf(cleaned);
        input.set(0, "Changed");
        System.out.println("published = " + published);
        System.out.println("cleaned = " + cleaned);

        var backing = new ArrayList<String>();
        backing.add(null);
        var view = Collections.unmodifiableList(backing);
        backing.add("X");
        System.out.println("view = " + view);

        var streamList = Stream.<String>of("An", null).toList();
        System.out.println("Stream.toList accepts null = "
                + (streamList.get(1) == null));
        try {
            Stream.<String>of("An", null)
                    .collect(Collectors.toUnmodifiableList());
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("toUnmodifiableList rejects null = true");
        }

        try {
            List.of("An", null);
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("List.of rejects null = true");
        }
        try {
            Set.of("An", null);
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("Set.of rejects null = true");
        }
        try {
            Map.of("a", null);
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("Map.of rejects null value = true");
        }
        try {
            Map.of(null, 1);
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("Map.of rejects null key = true");
        }

        var source = new HashMap<String, Integer>();
        source.put("a", 1);
        source.put("b", null);
        try {
            Map.copyOf(source);
            System.out.println("unexpected");
        } catch (NullPointerException expected) {
            System.out.println("Map.copyOf rejects null value = true");
        }
        source.remove("b");
        var publishedMap = Map.copyOf(source);
        source.put("c", 3);
        System.out.println("published map size = " + publishedMap.size());

        var ids = Set.copyOf(List.of(1, 1, 2));
        System.out.println("Set.copyOf unique size = " + ids.size());
    }
}
~~~

Run from the directory containing the file:

~~~bash
javac --release 17 CollectionNullBoundaryDemo.java
java CollectionNullBoundaryDemo
~~~

Exact stdout:

~~~text
List.copyOf rejects null = true
published = [An, Binh]
cleaned = [An, Binh]
view = [null, X]
Stream.toList accepts null = true
toUnmodifiableList rejects null = true
List.of rejects null = true
Set.of rejects null = true
Map.of rejects null value = true
Map.of rejects null key = true
Map.copyOf rejects null value = true
published map size = 1
Set.copyOf unique size = 2
~~~

**Detailed Analysis of the Output:**

1. `List.copyOf(input)` throws `NullPointerException` because `input` has a `null` element. The test catches the **exact exception type**, without depending on JVM-specific message text.
2. `filter(Objects::nonNull)` **intentionally** removes `null` elements. `toList()` creates an unmodifiable `List<String>` containing `An` and `Binh`; `List.copyOf(cleaned)` publishes a null-free result.
3. After `input.set(0, "Changed")`, `published` remains `[An, Binh]`: the snapshot from `List.copyOf` does not reflect subsequent structural or element-mapping changes in the input collection.
4. `Collections.unmodifiableList(backing)` creates a **view**; `backing.add("X")` makes `view` display `[null, X]`. Thus, a view can be unmodifiable by the caller yet still **contain null** and **see changes in the source**.
5. `Stream.toList()` creates an unmodifiable list, yet does not enforce a null-rejection policy like `Collectors.toUnmodifiableList()`. The test result shows the second element remains null.
6. `List.of`, `Set.of`, and `Map.of` all throw an exception right at the factory boundary when encountering a corresponding null.
7. `Map.copyOf(source)` rejects a map containing a null value. After removing that entry, the result has size 1 and does not change when a new entry is added to the source map.
8. `Set.copyOf(List.of(1, 1, 2))` returns a set with two distinct elements. The program **does not print the set's iteration order**, because order is not guaranteed.

## 5. Three Policies for Handling Data with `null`

### 5.1. Policy A — Reject Contract-Violating Input (Fail Fast)

This is usually the right choice when `null` represents corrupted data or a missing required field. Let the failure surface near the input boundary rather than letting it propagate deeper into the system.

~~~java
static List<String> publishNames(List<String> input) {
    Objects.requireNonNull(input, "input must not be null");
    return List.copyOf(input); // NPE if any element is null
}
~~~

The snippet above is a **method to place inside a class**, with `java.util.List` and `java.util.Objects` imported. It compiles on Java 17+.

In applications that need to pinpoint the exact failing element, check indices before copying:

~~~java
static List<String> requireNames(List<String> input) {
    Objects.requireNonNull(input, "input");
    for (int i = 0; i < input.size(); i++) {
        if (input.get(i) == null) {
            throw new IllegalArgumentException("Name missing at index " + i);
        }
    }
    return List.copyOf(input);
}
~~~

This makes the error message more meaningful for business logic. However, if the input collection can be concurrently modified by another thread, the check loop and copy are not an atomic transaction; an appropriate synchronization or snapshot strategy is required by the system design.

### 5.2. Policy B — Drop `null` When `null` Means "No Valid Item"

Only **filter** when the contract permits dropping missing items, such as a set of optional tags or a list of optional suggestions.

~~~java
static List<String> publishNonNullTags(List<String> input) {
    Objects.requireNonNull(input, "input");
    var withoutNulls = input.stream()
            .filter(Objects::nonNull)
            .toList();
    return List.copyOf(withoutNulls);
}
~~~

Dropping `null` elements **changes element count and positions**. If the input has 4 items and the second item is null, the output has only 3 items; subsequent indices shift left. Do not silently filter out nulls in data where counts or positions carry business meaning (e.g., columns of a record or steps of a transaction).

For `Set` and `Map`, design similarly while clarifying key/value rules, uniqueness, and missing-key cases. For example, you might reject a null key because the record identity cannot be determined, while dropping a null value if that is an explicit application rule.

### 5.3. Policy C — Model "Missing Data" Instead of Inserting `null`

When missing data is a **valid scenario that needs representation**, design an explicit contract. For example, use `Optional` at a single-value boundary:

~~~java
static java.util.Optional<String> normalizedName(String name) {
    return java.util.Optional.ofNullable(name)
            .map(String::trim)
            .filter(s -> !s.isEmpty());
}
~~~

This function returns `Optional.empty()` if the input is null or whitespace-only, and returns an `Optional<String>` with content otherwise. This is a **design example for a single value**; it does not mean every collection should store a bunch of `Optional` objects as elements.

When having zero elements is a normal outcome, instead of returning `null` for the whole collection, you can return `List.of()`, `Set.of()`, or `Map.of()`:

~~~java
static List<String> findNames(boolean found) {
    return found ? List.of("An") : List.of();
}
~~~

Choosing an empty collection instead of null is only appropriate when "no results" **does not need to be distinguished** from "data not loaded yet" or "error." If they must be distinguished, represent that with a dedicated result type or status.

## 6. `List.of`, `Set.of`, and `Map.of`: Errors Surface Immediately at Creation

~~~java
// The following lines illustrate runtime errors; do not run together if the program should continue.
var badList = List.of("A", null);           // NullPointerException
var badSet = Set.of("A", null);             // NullPointerException
var badValues = Map.of("A", null);         // NullPointerException
var badKeys = Map.of(null, 10);            // NullPointerException
~~~

Factory methods contain no automatic filter: upon encountering null, they **refuse to create the result**. This is a good property for enforcing a "no nulls" contract.

Note on using `Map.ofEntries`:

~~~java
// Map.entry already rejects null values:
var entry = Map.entry("A", null); // NullPointerException
~~~

Do not wait until `Map.ofEntries(entry)` hoping null checking happens there; `Map.entry` already has a contract excluding null keys/values.

### Additional Warning on Non-Null Errors

~~~java
// Repeated key, not a null error:
var duplicateKeys = Map.of("A", 1, "A", 2); // IllegalArgumentException
// Repeated set element:
var duplicateItems = Set.of("A", "A");      // IllegalArgumentException
~~~

`Set.copyOf` is allowed to collapse repeated elements into one set element. If data is not allowed to contain duplicate records, check for duplicates explicitly; `copyOf` **does not replace all validation**.

## 7. `copyOf` Is Not Just "Wrapping a Collection"

### 7.1. A Snapshot Differs from a Read-Only View

~~~java
var source = new ArrayList<>(List.of("A"));
var snapshot = List.copyOf(source);
var view = Collections.unmodifiableList(source);

source.add("B");

// snapshot is [A], view is [A, B]
~~~

`List.copyOf(source)` produces an unmodifiable list that does not reflect changes occurring **afterward** in `source`. `Collections.unmodifiableList(source)` produces a view that cannot be modified through the view yet still observes changes to the underlying list.

The same applies to `Set.copyOf`/`Map.copyOf` compared to `Collections.unmodifiableSet`/`Collections.unmodifiableMap`. However, do not claim that `copyOf` **always allocates a new object**: Java may reuse an already unmodifiable collection when appropriate. Rely only on **the contract for data and modifiability**, not on reference identity or allocation counts.

### 7.2. Still Shallow Immutability, Not Deep Copy

~~~java
var builder = new StringBuilder("A");
var contents = List.of(builder); // List<StringBuilder>, structurally unmodifiable
builder.append("B");
// contents.get(0).toString() is "AB"
~~~

The list disallows adding, removing, or replacing elements, yet the `StringBuilder` object inside can still change. Therefore, "unmodifiable" here primarily describes **collection structure**, not that the entire object graph is immutable. If deep immutability is needed, choose immutable element values or copy them yourself per contract.

### 7.3. `null` in a Map Has Two Independent Positions

~~~java
var source = new HashMap<String, Integer>();
source.put(null, 1); // HashMap allows one null key
source.put("A", null); // HashMap allows null values

// Map.copyOf(source) throws NullPointerException.
~~~

The boundary publishing an unmodifiable `Map<K,V>` must check **both keys and values**, not only value elements. Even if only one key or value is null, `Map.copyOf` rejects it. If you need to represent "key exists but value is absent," model that state deliberately rather than assuming modern unmodifiable maps still accept null.

## 8. Easily Confused Differences in Streams and Collectors

This point matters because an "unmodifiable" collection **does not automatically imply** "contains no null."

~~~java
var fromToList = Stream.<String>of("A", null).toList();
// Can contain null: [A, null], yet elements cannot be added/removed.

// The following line throws NullPointerException:
var fromCollector = Stream.<String>of("A", null)
        .collect(Collectors.toUnmodifiableList());
~~~

`Stream.toList()` was introduced in Java 16; it creates an unmodifiable list yet **lacks the null-exclusion requirement of `List.of` or `List.copyOf`**. Conversely, `Collectors.toUnmodifiableList()` was introduced in Java 10 and rejects null. The two expressions are **not equivalent regarding null rules**.

When you want output that is both unmodifiable and null-free, you can use one of these intentional strategies:

~~~java
var cleaned = source.stream().filter(Objects::nonNull).toList();
var result = List.copyOf(cleaned); // Confirms no nulls
~~~

Or if null must be rejected:

~~~java
var result = source.stream()
        .collect(Collectors.toUnmodifiableList()); // NPE on null
~~~

If detailed error information is needed, it is better to validate with business validation code before collecting. With `Collectors.toUnmodifiableSet` or `Collectors.toUnmodifiableMap`, the null-rejection policy also applies to elements or keys/values per each API. With ordinary `Collectors.toList()`, **do not rely on the result's mutability** because the API does not guarantee mutability; when you need explicit control, use `toCollection(ArrayList::new)`.

## 9. Integration at API, Service, and Model Boundaries

### 9.1. Receiving Potentially Missing Input

Suppose a service receives a list of tags from a request. There are two different contracts:

**Strict contract:** "The list must be present; each tag must not be null."

~~~java
static List<String> readTagsStrict(List<String> rawTags) {
    Objects.requireNonNull(rawTags, "rawTags");
    return List.copyOf(rawTags); // Rejects null elements
}
~~~

**Lenient contract:** "A null tag means no tag at that position; ignore this item."

~~~java
static List<String> readTagsLenient(List<String> rawTags) {
    Objects.requireNonNull(rawTags, "rawTags");
    var valid = rawTags.stream().filter(Objects::nonNull).toList();
    return List.copyOf(valid);
}
~~~

Both methods are valid Java code when placed inside a class with `List` and `Objects` imported. They are not equivalent in business semantics. Choose a method based on the public contract; do not default to filtering out nulls everywhere.

### 9.2. Avoid Misconceiving That `var` Makes Data Non-Null

~~~java
var input = new ArrayList<String>();
input.add(null); // ArrayList<String> can still hold null
var published = List.copyOf(input); // NPE at runtime
~~~

The inferred type of `input` is `ArrayList<String>`; the generic `String` is not a non-null annotation. `var` does not insert null checks and does not turn nullable values into non-null ones. It is the factory/copy method that enforces the contract when invoked.

### 9.3. Do Not Use NPE Messages as an Error-Checking API

Exception messages and stack trace locations can vary across JDKs/implementations. When business logic needs to return specific errors to a client, validate input and translate errors into structured messages in the request-handling layer; do not parse `NullPointerException` message strings.

### 9.4. Beware of Concurrently Modified Sources

If the source collection is modified across multiple threads right when checking or taking a snapshot, a "check each element → `copyOf`" sequence does not automatically provide an atomic guarantee. Thread-safe access and appropriate synchronization strategies are required. Returning an unmodifiable collection also does not make mutable objects inside thread-safe.

## 10. Misconceptions to Avoid

| Misconception | What is true |
| --- | --- |
| "`List<String>` cannot contain null." | Generic type parameters are not non-null constraints; `ArrayList<String>` can contain null. |
| "`var` infers types so it automatically forbids null." | `var` only determines static type; it does not alter null policies. |
| "`List.of` accepts null and keeps it like `ArrayList`." | `List.of` throws `NullPointerException`. |
| "`Map.of` only checks for null values." | It rejects **both null keys and null values**. |
| "`List.copyOf` automatically filters null elements." | It **rejects** sources containing null. |
| "`Collections.unmodifiableList` and `List.copyOf` are completely identical." | A view reflects changes to the backing collection, while `copyOf` creates a result that does not reflect subsequent source changes. |
| "Any unmodifiable collection is null-free." | Views can contain null; `Stream.toList()` can retain null. |
| "`Stream.toList` is equivalent to `Collectors.toUnmodifiableList` in all respects." | Both return unmodifiable results, yet differ in null policy. |
| "Nulls can be filtered without affecting business logic." | Dropping elements changes counts, positions, or data semantics. |
| "`Map.copyOf` only needs to check keys." | Neither keys nor values in the source map may be null. |
| "An unmodifiable list guarantees elements are also immutable." | Mutable objects inside can still change. |
| "`copyOf` always creates a new object." | The API may reuse a suitable collection; do not rely on identity. |

## 11. Self-Check Exercises

### Exercise 1. Choosing Safe Creation

~~~java
var raw = new ArrayList<String>();
raw.add("A");
raw.add(null);
~~~

Question: What will `List.copyOf(raw)` result in?

**Answer:** Throws `NullPointerException` at creation time rather than returning `[A, null]`.

### Exercise 2. Distinguishing View from Snapshot

~~~java
var backing = new ArrayList<String>();
backing.add(null);
var view = Collections.unmodifiableList(backing);
backing.add("B");
~~~

Question: What does `view` contain?

**Answer:** The view can display `[null, B]`. It cannot be modified via `view.add`, yet reflects changes on `backing`. This is not a null-free snapshot.

### Exercise 3. Evaluating Three Statements

~~~java
var a = Stream.<String>of("x", null).toList();
var b = Stream.<String>of("x", null)
        .collect(Collectors.toUnmodifiableList());
var c = Stream.<String>of("x", null)
        .filter(Objects::nonNull)
        .collect(Collectors.toUnmodifiableList());
~~~

**Answer:** `a` creates an unmodifiable list containing null; `b` throws `NullPointerException`; `c` returns an unmodifiable list containing only `"x"`. The three lines are independent cases since `b` throws an exception if run sequentially without catching it.

### Exercise 4. Map Rules

~~~java
var mutable = new HashMap<String, Integer>();
mutable.put("A", 1);
mutable.put("B", null);
~~~

Question: Is `Map.copyOf(mutable)` valid?

**Answer:** No; the null value causes `NullPointerException`. Likewise, a map containing a null key is also rejected.

### Exercise 5. Choosing Fail-Fast vs. Filter

The system receives three identifiers `["a", null, "c"]`. `null` at the second position means incoming data is missing required information.

**Answer:** **Reject** with a specific error at the second position; do not filter it out and shift `"c"` into a new position. If this were an optional suggestion list where null meant "omit suggestion," filtering could be reasonable. Policy must come from the business contract.

### Exercise 6. Does `copyOf` Guarantee Deep Immutability?

~~~java
var mutableItem = new StringBuilder("A");
var list = List.of(mutableItem);
mutableItem.append("B");
~~~

**Answer:** No. `list.get(0).toString()` becomes `"AB"`. The collection disallows structural modification, yet elements can be mutable.

### Exercise 7. Why Doesn't `Set.copyOf(List.of(1,1,2))` Produce Three Elements?

**Answer:** `Set` does not contain duplicate elements under equality; `Set.copyOf` yields two distinct values. This is a set rule, independent of null checking.

### Exercise 8. When the Source Is Already Unmodifiable

Question: Does `List.copyOf(existingList)` always return an object with `!=` identity from `existingList`?

**Answer:** Do not assume so. When the source is already a suitable unmodifiable list, `copyOf` may not create a new copy. Test the value contract, not object identity.

## 12. Current Official Documentation

- [Java SE API — `List.of` and `List.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): unmodifiable lists, null rejection, `copyOf` not reflecting subsequent source edits.
- [Java SE API — `Set.of` and `Set.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html): null rejection, duplicate element rules.
- [Java SE API — `Map.of`, `Map.ofEntries`, and `Map.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): null key/value rejection, unmodifiable copies.
- [Java SE API — `Collections.unmodifiableList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableList(java.util.List)): read-only view over a backing collection, not a null-validating snapshot.
- [Java SE API — `Stream.toList()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#toList()): unmodifiable list since Java 16.
- [Java SE API — `Collectors.toUnmodifiableList()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableList()): Java 10 collector that rejects null elements.
- [Java SE API — `Objects.requireNonNull`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)): checking null data at boundaries.
- [JEP 269 — Convenience Factory Methods for Collections](https://openjdk.org/jeps/269): origin of the Java 9 collection factories, still used today.

**Practical rule:** At the boundary from untrusted data to a published collection, **decide the null policy first**: reject missing required input, drop nulls only when the contract permits, or model missing state with an explicit type. Then use `List.copyOf`, `Set.copyOf`, or `Map.copyOf` to produce an unmodifiable, null-free result that does not reflect subsequent changes in the source. Do not mistake a read-only view or `Stream.toList()` for a null-validation step.