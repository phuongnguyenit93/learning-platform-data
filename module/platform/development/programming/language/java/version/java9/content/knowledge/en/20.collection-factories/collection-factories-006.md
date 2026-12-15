# Handling Duplicate Set Elements or Duplicate Map Keys in Java

## 1. Distinguishing Set Elements and Map Keys

A Set is a collection that retains only one element in each group of elements considered equal according to the Set's comparison rules. When adding an element that already exists, a Set does not create a second copy.

A Map stores key-value pairs. Each key maps to at most one value at a time. When putting a key that already exists into a Map, the update operation typically replaces the old value with the new value. Values for different keys can still be identical.

Collection-creation APIs have different rules for handling duplicates:

- **Set.of(...)** rejects duplicate elements and throws **IllegalArgumentException**.
- **Map.of(...)** and **Map.ofEntries(...)** reject duplicate keys and throw **IllegalArgumentException**.
- **Set.add(element)** returns **false** if the Set already contains an equivalent element.
- **Map.put(key, value)** replaces the value of an existing key and returns the previous value.
- **Set.copyOf(collection)** deduplicates according to Set rules; one representative element is kept.
- **Collectors.toMap(...)** without a merge function throws **IllegalStateException** if multiple elements produce the same key.

Therefore, choose the behavior suited to your goal: reject duplicate data, ignore duplicates, overwrite values, merge data, or group multiple values under the same key.

## 2. Set.of Rejects Duplicate Elements

**Set.of** is a factory method available since Java 9. This method creates an unmodifiable Set and requires that input elements not duplicate each other:

~~~java
Set<String> languages = Set.of("Java", "Kotlin");

// Throws IllegalArgumentException because "Java" appears twice.
Set<String> invalid = Set.of("Java", "Kotlin", "Java");
~~~

Duplicate checking is based on element equality. If two objects are considered equal, they cannot both appear in a Set created with **Set.of**. In addition to duplicate errors, this factory also rejects **null** with **NullPointerException**.

When input data may contain duplicate elements and the goal is to keep a single representative, use a mutable Set or **Set.copyOf** after clearly defining the data policy. Do not call **Set.of** directly on unvalidated data if duplication is a possible scenario.

## 3. Set.add Reports Whether an Element Already Exists

For a mutable Set such as **HashSet**, the **add** method does not throw an error simply because the element is already present:

~~~java
Set<String> languages = new HashSet<>();

boolean first = languages.add("Java");
boolean second = languages.add("Java");

System.out.println(first);
System.out.println(second);
System.out.println(languages.size());
~~~

Output:

~~~text
true
false
1
~~~

The return value indicates whether the Set was modified:

- **true**: the element was newly added.
- **false**: the Set already had an equivalent element, so no duplicate was added.

You can use this result to detect duplicates right where data is entered:

~~~java
if (!languages.add(input)) {
    System.out.println("Element already exists");
}
~~~

This is useful when you want to deduplicate while continuing to process the remaining elements. If you need to report an error or reject the entire input when a duplicate is detected, check the result of **add** and explicitly decide how to handle it.

## 4. Map.of and Map.ofEntries Reject Duplicate Keys

A Map cannot store two independent mappings for the same key. The **Map.of** and **Map.ofEntries** factory methods require distinct keys:

~~~java
Map<String, Integer> versions = Map.of(
    "Java", 17,
    "Kotlin", 2
);

// Throws IllegalArgumentException because key "Java" is repeated.
Map<String, Integer> invalid = Map.of(
    "Java", 17,
    "Kotlin", 2,
    "Java", 21
);
~~~

For **Map.ofEntries**, the same rule applies to entries:

~~~java
Map<String, Integer> versions = Map.ofEntries(
    Map.entry("Java", 17),
    Map.entry("Kotlin", 2)
);

// Throws IllegalArgumentException because two entries have the same key.
Map<String, Integer> invalid = Map.ofEntries(
    Map.entry("Java", 17),
    Map.entry("Java", 21)
);
~~~

These factories also reject **null** keys or values. When duplicate keys occur, they throw **IllegalArgumentException**; when a key or value is **null**, they throw **NullPointerException**.

Keys must be unique, but values do not need to be unique:

~~~java
Map<String, Integer> scores = Map.of(
    "An", 10,
    "Binh", 10
);
~~~

The example above is valid because two different keys can map to the same value 10.

## 5. Map.put Replaces the Value of an Existing Key

For a mutable Map such as **HashMap**, **put** updates the mapping when the key already exists. The method returns the previous value; if the key was not yet present, the result is normally **null**:

~~~java
Map<String, Integer> versions = new HashMap<>();

Integer previousFirst = versions.put("Java", 17);
Integer previousSecond = versions.put("Java", 21);

System.out.println(previousFirst);
System.out.println(previousSecond);
System.out.println(versions.get("Java"));
~~~

Output:

~~~text
null
17
21
~~~

The first call adds the key Java with value 17. The second call replaces the value with 21 and returns the old value 17. The Map still has only one mapping for the key Java.

If you need to distinguish a missing key from an existing key mapped to **null** in a Map that permits null, use **containsKey** before updating. With Map factories like **Map.of**, null values are not allowed, so this ambiguity does not arise.

## 6. Set.copyOf Handles Duplicates by Keeping One Element

**Set.copyOf** has been available since Java 10. It accepts a Collection and creates an unmodifiable Set. If the source collection contains multiple equal elements, the result retains only one representative element from each duplicate group:

~~~java
List<String> source = List.of("Java", "Kotlin", "Java");
Set<String> unique = Set.copyOf(source);

System.out.println(unique.size());
System.out.println(unique.contains("Java"));
~~~

Output:

~~~text
2
true
~~~

This is an important difference between **Set.of** and **Set.copyOf**:

| API | When input has duplicate elements |
|---|---|
| **Set.of(...)** | Throws **IllegalArgumentException** |
| **Set.copyOf(collection)** | Retains one representative element, removes duplicates |

Do not rely on which exact object among equal objects is retained. If equal objects carry different auxiliary information, define an object-selection policy before creating the Set.

**Set.copyOf** also rejects **null** elements. If the source collection contains null, the method throws **NullPointerException** instead of filtering out null automatically.

## 7. Collectors.toMap and Resolving Duplicate Keys in Streams

When converting a Stream into a Map, multiple elements may produce the same key. The two-parameter overload of **Collectors.toMap** does not automatically pick a winning value:

~~~java
List<String> languages = List.of("Java", "Kotlin", "Java");

Map<String, Integer> lengths = languages.stream()
    .collect(Collectors.toMap(
        Function.identity(),
        String::length
    ));
~~~

The snippet above throws **IllegalStateException** because two Java elements produce the same key Java. This is a collection-time error, distinct from the **IllegalArgumentException** thrown by **Map.of**.

If there is a merging policy, use the overload with a merge function:

~~~java
Map<String, Integer> counts = languages.stream()
    .collect(Collectors.toMap(
        Function.identity(),
        language -> 1,
        Integer::sum
    ));
~~~

The resulting Map has Java equal to 2 and Kotlin equal to 1. The merge function receives the old value and the new value and returns the value to store. Some commonly used policies:

~~~java
// Keep the first occurrence.
(oldValue, newValue) -> oldValue

// Keep the last occurrence.
(oldValue, newValue) -> newValue

// Merge by addition.
Integer::sum
~~~

If you need to control the type of Map created, the four-parameter overload lets you pass a Map supplier:

~~~java
Map<String, Integer> counts = languages.stream()
    .collect(Collectors.toMap(
        Function.identity(),
        language -> 1,
        Integer::sum,
        LinkedHashMap::new
    ));
~~~

**LinkedHashMap** preserves iteration order by insertion order. If order is not a requirement, the simpler three-parameter overload can be used.

## 8. When All Values Sharing the Same Key Must Be Kept

If elements with duplicate keys are all meaningful and should not be discarded or overwritten, group them into a list using **Collectors.groupingBy**:

~~~java
List<String> events = List.of("login", "purchase", "login");

Map<String, List<String>> grouped = events.stream()
    .collect(Collectors.groupingBy(Function.identity()));
~~~

The result is a Map with one key per event type, while the value list holds all occurrences. This is appropriate when you need to count, aggregate, or process all records belonging to the same group.

Another option is to iterate manually and use **computeIfAbsent** to add each element to a list by key. This approach is useful when custom logic is needed during grouping.

## 9. Rules for Determining Whether Two Elements or Keys Are Duplicates

How duplicates are determined depends on the type of Set or Map:

- **HashSet** and **HashMap** rely on **hashCode()** and **equals()**. Two objects equal according to **equals** must have the same **hashCode**.
- **TreeSet** and **TreeMap** rely on natural ordering or a Comparator. If the comparison returns 0, the structure treats the two elements or keys as equivalent for storage purposes.
- Factory Sets and Maps follow the equality rules of the Set/Map contract; do not rely on object identity to determine duplicates.

For example, TreeSet does not distinguish two strings differing only in case when using a case-insensitive comparator:

~~~java
Set<String> names = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

System.out.println(names.add("Java"));
System.out.println(names.add("JAVA"));
System.out.println(names.size());
~~~

Output:

~~~text
true
false
1
~~~

Even though the two strings differ according to **String.equals**, the comparator returns 0, so TreeSet does not add the second element. TreeMap behaves similarly for keys: the comparator decides whether two keys occupy the same key slot.

For custom classes used in HashSet or as HashMap keys, **equals** and **hashCode** must be implemented consistently. If two objects are equal but have different hash codes, hash-based structures may fail to recognize them as the same element or key as expected.

## 10. Runnable Example

The following program verifies key behaviors: factories rejecting duplicates, Set.add ignoring duplicates, Map.put replacing values, Set.copyOf merging duplicates, Stream toMap requiring a merge function, and TreeSet obeying a Comparator.

**File DuplicateCollectionsDemo.java:**

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DuplicateCollectionsDemo {
    private static void expectIllegalArgument(String label, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError("Expected IllegalArgumentException: " + label);
        } catch (IllegalArgumentException expected) {
            System.out.println(label + ": rejected");
        }
    }

    private static void expectIllegalState(String label, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError("Expected IllegalStateException: " + label);
        } catch (IllegalStateException expected) {
            System.out.println(label + ": rejected");
        }
    }

    public static void main(String[] args) {
        expectIllegalArgument("Set.of duplicate", () -> Set.of("Java", "Java"));
        expectIllegalArgument("Map.of duplicate key",
                () -> Map.of("Java", 17, "Java", 21));
        expectIllegalArgument("Map.ofEntries duplicate key", () -> Map.ofEntries(
                Map.entry("Java", 17), Map.entry("Java", 21)));

        Set<String> set = new HashSet<>();
        System.out.println("Set.add first: " + set.add("Java"));
        System.out.println("Set.add duplicate: " + set.add("Java"));
        Set<String> copied = Set.copyOf(List.of("Java", "Java"));
        System.out.println("Set.copyOf duplicate count: " + copied.size());

        Map<String, Integer> map = new HashMap<>();
        System.out.println("Map.put first previous: " + map.put("Java", 17));
        System.out.println("Map.put duplicate previous: " + map.put("Java", 21));
        System.out.println("Map.put final value: " + map.get("Java"));

        List<String> languages = List.of("Java", "Kotlin", "Java");
        expectIllegalState("Collectors.toMap duplicate key", () -> languages.stream()
                .collect(Collectors.toMap(Function.identity(), String::length)));
        Map<String, Integer> merged = languages.stream().collect(Collectors.toMap(
                Function.identity(), String::length, Integer::sum));
        System.out.println("toMap merged Java: " + merged.get("Java"));
        System.out.println("toMap merged Kotlin: " + merged.get("Kotlin"));

        Set<String> caseInsensitive = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        System.out.println("TreeSet first: " + caseInsensitive.add("Java"));
        System.out.println("TreeSet case variant: " + caseInsensitive.add("JAVA"));
        System.out.println("TreeSet size: " + caseInsensitive.size());
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all DuplicateCollectionsDemo.java
java DuplicateCollectionsDemo
~~~

Expected output:

~~~text
Set.of duplicate: rejected
Map.of duplicate key: rejected
Map.ofEntries duplicate key: rejected
Set.add first: true
Set.add duplicate: false
Set.copyOf duplicate count: 1
Map.put first previous: null
Map.put duplicate previous: 17
Map.put final value: 21
Collectors.toMap duplicate key: rejected
toMap merged Java: 8
toMap merged Kotlin: 6
TreeSet first: true
TreeSet case variant: false
TreeSet size: 1
~~~

## 11. Choosing Handling Strategy by Data Requirements

| Requirement | Approach |
|---|---|
| Duplicate data is an error and must be caught immediately upon creation | **Set.of**, **Map.of**, **Map.ofEntries** |
| Skip an existing Set element | Check the return value of **Set.add** |
| Update the value of an existing key | **Map.put** |
| Create an unmodifiable Set while accepting duplicate inputs | **Set.copyOf** |
| Merge values when a Stream produces duplicate keys | **Collectors.toMap** with a merge function |
| Keep all elements sharing the same key | **Collectors.groupingBy** |
| Determine duplicates using a custom order | **TreeSet** or **TreeMap** with an appropriate Comparator |

Before selecting an API, answer three questions: is duplicate data valid, if valid which copy is kept, and if multiple values share a key should they be overwritten, merged, or all kept? A clear policy prevents unintended data loss.

## 12. Key Takeaways

A Set keeps only one element according to its comparison rules; a Map keeps only one mapping per key. **Set.of**, **Map.of**, and **Map.ofEntries** reject duplicates with **IllegalArgumentException**. **Set.add** returns false when the element is already present, while **Map.put** replaces the old value and returns the previous value. **Set.copyOf** keeps one representative among duplicate elements. When building a Map from a Stream, provide a merge function if you want to resolve duplicate keys, or use **groupingBy** if you need to keep all values in each group.
