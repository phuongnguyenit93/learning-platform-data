# Null Rejection Rules in Java Collection Factories

## 1. Meaning of the Rule

In Java, several collection-creation APIs are designed to accept only valid elements and mappings at creation time. These APIs reject `null` values instead of holding an element or key that references no object.

This rule is especially important for the compact factory methods introduced in Java 9:

- `List.of(...)` does not accept `null` elements.
- `Set.of(...)` does not accept `null` elements.
- `Map.of(...)` and `Map.ofEntries(...)` do not accept `null` keys or values.
- `Map.entry(key, value)` also rejects `null` keys and values.

The `copyOf` methods added in Java 10 apply the same rule:

- `List.copyOf(collection)` rejects `null` elements.
- `Set.copyOf(collection)` rejects `null` elements.
- `Map.copyOf(map)` rejects `null` keys or values.

When the input violates this rule, the API throws `NullPointerException`. Therefore, if a source collection contains `null`, converting it with `copyOf` will fail at the time the target collection is created.

## 2. Rules by Collection Type

### List

`List.of` allows creating a concise, ordered list that permits duplicate elements, but does not allow `null`:

~~~java
List<String> languages = List.of("Java", "Kotlin");
List<String> invalid = List.of("Java", null); // NullPointerException
~~~

A list created with `List.of` is structurally unmodifiable: elements cannot be added, removed, or replaced. This list also does not accept `null` right from initialization.

`List.copyOf` creates an unmodifiable list from an existing collection. If the source collection contains `null`, the method throws `NullPointerException`:

~~~java
List<String> source = new ArrayList<>();
source.add("Java");
source.add(null);

List<String> copy = List.copyOf(source); // NullPointerException
~~~

Duplicate elements in a List are preserved. The rule against `null` does not imply a rule for removing duplicate elements.

### Set

`Set.of` and `Set.copyOf` also reject `null`. In addition, `Set.of` rejects duplicate elements and throws `IllegalArgumentException` in that case:

~~~java
Set<String> languages = Set.of("Java", "Kotlin");
Set<String> invalidNull = Set.of("Java", null); // NullPointerException
Set<String> invalidDuplicate = Set.of("Java", "Java"); // IllegalArgumentException
~~~

`Set.copyOf` creates an unmodifiable Set and does not accept `null` elements. If the source collection contains multiple equal elements, the target Set keeps only one representative element according to Set rules; this differs from a `null` error.

### Map

For a Map, both keys and values must be non-`null`:

~~~java
Map<String, Integer> versions = Map.of(
    "Java", 17,
    "Kotlin", 2
);

Map<String, Integer> invalidKey =
    Map.of(null, 17); // NullPointerException

Map<String, Integer> invalidValue =
    Map.of("Java", null); // NullPointerException
~~~

`Map.ofEntries` also does not accept `null` keys or values. If `Map.entry` is used to create each pair, `Map.entry` itself already rejects `null` in both positions:

~~~java
Map<String, Integer> versions = Map.ofEntries(
    Map.entry("Java", 17),
    Map.entry("Kotlin", 2)
);
~~~

Maps created by these factories are unmodifiable. Duplicate keys in `Map.of` or `Map.ofEntries` cause `IllegalArgumentException`; this is a different error from `NullPointerException` caused by a `null` key or value.

`Map.copyOf` also checks both keys and values in the source Map. A source Map that permits `null`, such as `HashMap`, can still cause `Map.copyOf` to throw `NullPointerException`.

## 3. copyOf Does Not Sanitize Null Data

`copyOf` should not be misunderstood as a method that automatically filters out invalid elements. It creates an unmodifiable collection from source data and requires the data to conform to the target collection's rules.

Example:

~~~java
List<String> source = Arrays.asList("Java", null, "Kotlin");

// Throws NullPointerException; does not automatically drop null elements.
List<String> immutable = List.copyOf(source);
~~~

If business logic wants to skip `null` values, filter explicitly before calling `copyOf`:

~~~java
List<String> immutable = source.stream()
    .filter(Objects::nonNull)
    .toList();
~~~

`Stream.toList()` is available since Java 16 and returns an unmodifiable List. In the example above, `null` elements are removed by `filter`, not by `toList()`. The filtering step should be explicit so readers understand the application's data policy.

If business logic needs to retain `null`, do not use factories or `copyOf` methods with `null`-rejection rules; choose a collection suited to that requirement.

## 4. Not Every Java Collection Rejects Null

Mutable collections such as `ArrayList`, `HashSet`, and `HashMap` permit `null` per their API contracts:

- `ArrayList` can contain multiple `null` elements.
- `HashSet` can contain one `null` element.
- `HashMap` allows one `null` key and multiple `null` values.

`Arrays.asList` also allows `null`, though the returned list has a fixed size and is backed by the original array. Elements can be replaced via `set`, but elements cannot be added or removed.

~~~java
List<String> mutable = new ArrayList<>();
mutable.add(null); // Valid

List<String> fixedSize = Arrays.asList("Java", null); // Valid
fixedSize.set(1, "Kotlin"); // Valid
// fixedSize.add("Go"); // UnsupportedOperationException
~~~

Wrapping a collection with `Collections.unmodifiableList` does not automatically check or remove existing `null` elements either. The wrapper only blocks mutating operations through the wrapper:

~~~java
List<String> source = new ArrayList<>();
source.add(null);

List<String> view = Collections.unmodifiableList(source);
// view still contains null; view.add("Java") will be blocked.
~~~

Therefore, you cannot infer that an unmodifiable collection definitely contains no `null`. Check the specific collection creation API.

## 5. Distinguishing Optional.of and Optional.ofNullable

`Optional` is not a List, Set, or Map, but it is commonly used to represent a potentially absent value:

- `Optional.of(value)` requires `value` to be non-`null`; if `null` is passed, it throws `NullPointerException`.
- `Optional.ofNullable(value)` accepts `null`; if the value is `null`, it creates `Optional.empty()`.

~~~java
Optional<String> required = Optional.of("Java");
Optional<String> empty = Optional.ofNullable(null);

// Optional<String> invalid = Optional.of(null);
// NullPointerException
~~~

If a method might not find data, returning `Optional<T>` is usually clearer than using `null` as an absence signal. Do not use Optional as a replacement for every null case inside data structures.

## 6. Checking for Null at Application API Boundaries

When writing your own methods or constructors, clearly define whether a parameter is required to be non-`null`. If required, you can validate right at the start of the method using `Objects.requireNonNull`:

~~~java
import java.util.Objects;

public class UserService {
    public void register(String username) {
        Objects.requireNonNull(username, "username");
        // Process username after confirming it is non-null.
    }
}
~~~

This makes the method contract clear and detects invalid data close to where it enters the system. If `null` is a valid value, handle it intentionally rather than checking and throwing an error.

For a Map that permits `null` values, a `get(key)` result of `null` can have two meanings: the key does not exist, or the key exists with a `null` value. When you need to distinguish them, use `containsKey(key)`. For a Map created with `Map.of` or `Map.copyOf`, `null` values cannot occur, so this ambiguity does not arise from data stored in that Map.

## 7. Runnable Example

The program below tests factories that do not accept `null`, then contrasts them with collections that allow `null` and the usage of `Optional.ofNullable`.

**File `NullRejectionDemo.java`:**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

public class NullRejectionDemo {
    private static void expectNullPointer(String label, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError("Expected NullPointerException: " + label);
        } catch (NullPointerException expected) {
            System.out.println(label + ": rejected");
        }
    }

    public static void main(String[] args) {
        expectNullPointer("List.of element", () -> List.of("Java", (String) null));
        expectNullPointer("Set.of element", () -> Set.of("Java", (String) null));
        expectNullPointer("Map.of key", () -> Map.of((String) null, "Java"));
        expectNullPointer("Map.of value", () -> Map.of("language", (String) null));

        List<String> source = Arrays.asList("Java", null);
        expectNullPointer("List.copyOf element", () -> List.copyOf(source));
        expectNullPointer("Set.copyOf element", () -> Set.copyOf(source));

        Map<String, String> nullKeyMap = new HashMap<>();
        nullKeyMap.put(null, "Java");
        expectNullPointer("Map.copyOf key", () -> Map.copyOf(nullKeyMap));

        Map<String, String> nullValueMap = new HashMap<>();
        nullValueMap.put("language", null);
        expectNullPointer("Map.copyOf value", () -> Map.copyOf(nullValueMap));

        List<String> mutable = new ArrayList<>();
        mutable.add(null);
        System.out.println("ArrayList stores null: " + mutable.contains(null));
        System.out.println("Arrays.asList stores null: "
                + Arrays.asList("Java", null).contains(null));
        System.out.println("Optional.ofNullable(null) is empty: "
                + Optional.ofNullable(null).isEmpty());
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all NullRejectionDemo.java
java NullRejectionDemo
~~~

Expected output:

~~~text
List.of element: rejected
Set.of element: rejected
Map.of key: rejected
Map.of value: rejected
List.copyOf element: rejected
Set.copyOf element: rejected
Map.copyOf key: rejected
Map.copyOf value: rejected
ArrayList stores null: true
Arrays.asList stores null: true
Optional.ofNullable(null) is empty: true
~~~

The `expectNullPointer` helper only prints the result when the operation actually throws `NullPointerException`. If the operation does not throw an error, `AssertionError` fails the program, so the example also verifies expected behavior rather than merely printing an assumed message.

## 8. Common Mistakes and Choosing an API

| Need | Suitable API | Null rule |
|---|---|---|
| Create an unmodifiable List from known elements | `List.of` | Rejects null |
| Create an unmodifiable Set from known elements | `Set.of` | Rejects null |
| Create an unmodifiable Map from key/value pairs | `Map.of`, `Map.ofEntries` | Rejects null in keys and values |
| Create an unmodifiable copy from an existing collection | `List.copyOf`, `Set.copyOf`, `Map.copyOf` | Rejects null |
| Need a mutable List that permits null | `ArrayList` | Permits null |
| Need a mutable Map that permits null | `HashMap` | Permits null key/value |
| Represent a potentially absent result | `Optional.ofNullable` | Converts null to Optional.empty |

Mistakes to avoid:

- Passing a collection containing `null` to `List.copyOf`, `Set.copyOf`, or `Map.copyOf` assuming the method will automatically filter the data.
- Using `List.of` when input data may contain `null` without validating or handling it first.
- Assuming an unmodifiable wrapper will automatically remove `null`.
- Confusing `NullPointerException` caused by null with `IllegalArgumentException` caused by duplicate elements in `Set.of` or duplicate keys in `Map.of`.
- Using `Optional.of` when input may be null; in that case decide clearly whether to reject with `of` or represent absence with `ofNullable`.

## 9. Key Takeaways

Compact factories `List.of`, `Set.of`, `Map.of`, and the `copyOf` methods reject `null` to ensure internal data conforms to their contracts. Errors are reported via `NullPointerException` right inside the collection-creation operation. Collections such as `ArrayList`, `HashSet`, and `HashMap` can still permit null, so choose an API according to the application's data policy. If null means no value, represent it explicitly with `Optional.ofNullable` or handle it at API boundaries.
