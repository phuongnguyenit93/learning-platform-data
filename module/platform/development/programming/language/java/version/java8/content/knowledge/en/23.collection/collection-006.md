# Collection: Distinguishing Source Mutation from Creating a New Result (Java 8+)

## 1. Reading Code and Identifying: Which Data Actually Changes?

A Java program can process the same list in two completely different ways:

- **Source mutation (in-place update):** directly modifying the contents of an existing Collection, such as adding, removing, replacing, or sorting elements.
- **Creating a new result (result materialization / copy):** reading data from the source and constructing a separate object holding the result, such as a filtered list or transformed list.

A common point of confusion is that **both approaches can produce a new result variable**. Having a new variable does not mean the new data is independent, and a call returning a Collection does not mean that Collection is a copy. For example, **subList** returns a **view** linked to the original List, whereas **new ArrayList<>(source)** creates a separate list structure.

In modern Java, to know whether a call mutates the source, you must check **the contract of the specific API** and how the lambda is written, rather than relying solely on the method name.

### Learning Objectives

After this lesson, you will know how to:

1. Distinguish direct mutating operations such as **add**, **removeIf**, **replaceAll**, **sort**, and **Map.put** from **Stream.filter/map/sorted** creating results upon collection.
2. Understand the differences among a **structurally independent copy**, an **unmodifiable snapshot**, an **unmodifiable view**, and a **view capable of mutating the source**.
3. Understand why a **shallow copy** does not guarantee independence from mutations inside element objects.
4. Choose the right API based on requirements for preserving original data, updating in place, protecting results, or Java 8 compatibility.
5. Avoid side effects in Streams and errors from mutating a Collection while iterating it.

All knowledge below remains valid. APIs added after Java 8 are explicitly marked with their version.

## 2. Orientation Table: Mutation, New Results, and Views

| Call | Mutates Source Collection? | Produced Value / Properties |
| --- | --- | --- |
| **list.add(x)** | Yes, if List supports it | boolean or void depending on overload |
| **list.remove(x)**, **list.removeIf(p)** | Yes, if supported | boolean |
| **list.clear()** | Yes, if supported | void |
| **list.set(i, x)** | Yes, replaces element at index i | Returns the old element |
| **list.replaceAll(f)** | Yes | void |
| **list.sort(comparator)** | Yes | void |
| **Collections.sort(list)** | Yes, on the passed List | void |
| **list.stream().filter(p)** | Does not automatically mutate source | New Stream, no List yet |
| **list.stream().map(f)** | Does not automatically mutate source if mapper has no side effects | New Stream, no List yet |
| **list.stream().sorted()** | Does not automatically re-sort source List | New Stream; after terminal op, produces result |
| **stream.collect(toCollection(ArrayList::new))** | Does not mutate source if pipeline is pure | Separately accumulated ArrayList |
| **stream.toList()** | Does not automatically mutate source if pipeline is pure | List disallowing mutation, Java 16+ |
| **new ArrayList<>(list)** | No | Mutable structural copy, shallow |
| **List.copyOf(list)** | No | Unmodifiable List, does not reflect later structural changes; Java 10+ |
| **Collections.unmodifiableList(list)** | Does not mutate itself, yet **does not copy** either | Read-only view; changes from original List remain visible |
| **list.subList(from, to)** | Does not mutate immediately; view can mutate original List | Sublist linked to the backing List |
| **map.keySet()**, **map.values()** | Does not mutate immediately; many operations on view affect Map | Views backed by the original Map |

**Note:** Mutating methods in Collection/List interfaces are often **optional operations**. An unmodifiable List can throw **UnsupportedOperationException** when a mutator is called. Not every variable declared as **List<T>** supports adding or removing elements.

The concept of **not mutating the source** in Streams assumes mappers/predicates behave properly and do not themselves mutate the source List or objects via side effects.

## 3. Mutating a List Directly: Changes Are Immediately Visible on the Old Variable

### 3.1. add, remove, clear, and set

~~~java
List<String> source = new ArrayList<>(Arrays.asList("An", "Binh"));

source.add("Chi");       // source becomes [An, Binh, Chi]
source.remove("Binh");   // source becomes [An, Chi]
source.set(0, "Lan");    // source becomes [Lan, Chi]
~~~

The calls above mutate the ArrayList object that `source` references. If another variable also references **the same List**, it sees those changes:

~~~java
List<String> source = new ArrayList<>(List.of("An", "Binh"));
List<String> alias = source; // Two variables point to the same List.

alias.add("Chi");
System.out.println(source); // [An, Binh, Chi]
~~~

**Assigning a reference to another variable does not create a copy.** To have two independent list structures, you must create a separate result Collection.

### 3.2. removeIf Is Mutation, Distinct from filter

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi", "Binh"));

source.removeIf("Binh"::equals);
System.out.println(source); // [An, Chi]
~~~

**removeIf** traverses the source and removes elements matching the predicate if the Collection supports it. The return value is **boolean**: true when at least one element was removed, not a filtered list.

By contrast:

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi", "Binh"));

List<String> withoutBinh = source.stream()
        .filter(s -> !s.equals("Binh"))
        .collect(Collectors.toCollection(ArrayList::new));

System.out.println(source);      // [An, Binh, Chi, Binh]
System.out.println(withoutBinh); // [An, Chi]
~~~

The **filter** line describes the values to keep; collecting into a new ArrayList produces the result. The source is unchanged. This is the first pair of operations to compare when choosing between **in-place** and **copy**.

### 3.3. replaceAll Is Mutation, Distinct from map

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList(" an ", " binh "));

source.replaceAll(String::trim);
System.out.println(source); // [an, binh]
~~~

**List.replaceAll** replaces each element of the List with the result of applying the function. Conversely:

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList(" an ", " binh "));

List<String> trimmed = source.stream()
        .map(String::trim)
        .collect(Collectors.toCollection(ArrayList::new));

System.out.println(source);  // [ an ,  binh ]
System.out.println(trimmed); // [an, binh]
~~~

**Stream.map** creates a logical transformation step in a pipeline. No result Collection exists until a terminal operation is invoked, here **collect**.

### 3.4. sort Is Mutation, Distinct from sorted

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("Chi", "An", "Binh"));

source.sort(Comparator.naturalOrder());
System.out.println(source); // [An, Binh, Chi]
~~~

**List.sort** and **Collections.sort** mutate the provided List itself if the List allows replacing elements. Conversely:

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("Chi", "An", "Binh"));

List<String> sortedCopy = source.stream()
        .sorted()
        .collect(Collectors.toCollection(ArrayList::new));

System.out.println(source);     // [Chi, An, Binh]
System.out.println(sortedCopy); // [An, Binh, Chi]
~~~

**Stream.sorted** is an intermediate operation. With a List source having encounter order and a terminal operation preserving that order, the result is sorted without reordering the original List.

## 4. Streams Do Not Mutate the Source Themselves, Yet Lambdas Can

Compare two mappers:

~~~java
// Pure approach, does not mutate source elements:
List<String> normalized = source.stream()
        .map(String::trim)
        .collect(Collectors.toList());

// Counter-example: mapper has side effects on source objects.
List<Employee> sameObjects = employees.stream()
        .map(e -> {
            e.setName(e.getName().trim()); // Mutates existing object.
            return e;
        })
        .collect(Collectors.toList());
~~~

The second snippet is only **illustrative code** assuming Employee has getName/setName; it is not a standalone runnable program. Even though Collectors creates a result List, **the old Employee objects are still mutated** because the mapper calls a setter.

Lambdas in Streams should be **stateless** and **non-interfering**: do not interfere with the source while the pipeline runs and do not depend on mutable state being altered. In particular, **do not mutate the source Collection while traversing it with a Stream**.

Dangerous situation:

~~~java
// Do not do this:
source.stream().filter(s -> {
    source.remove(s); // Mutates the exact Collection being traversed.
    return true;
}).count();
~~~

This snippet can cause errors, unexpected behavior, or optimizations where lambdas do not execute the way the author assumed. **Do not rely on Stream side effects to implement source-updating business logic.**

If the requirement is changing source contents, choose an appropriate mutator or an intentional update mechanism. If the requirement is transforming data to obtain a new result, use a pure pipeline and an appropriate collector.

## 5. Runnable Program: Comparing Mutation, Copy, and View

Create file **CollectionMutationVsResultDemo.java**. The code uses Java 17+, including **List.copyOf** (Java 10+) and **Stream.toList** (Java 16+).

~~~java
import java.util.*;
import java.util.stream.*;

public class CollectionMutationVsResultDemo {
    static final class Person {
        String name;

        Person(String name) {
            this.name = name;
        }

        @Override
        public String toString() {
            return name;
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(
                Arrays.asList(" Lan ", "Binh", "An", "Binh"));

        List<String> filtered = source.stream()
                .filter(s -> s.startsWith("B"))
                .collect(Collectors.toCollection(ArrayList::new));

        System.out.println("source after filter: " + source);
        System.out.println("new filtered list: " + filtered);

        source.removeIf("Binh"::equals);
        source.replaceAll(String::trim);
        source.sort(Comparator.naturalOrder());

        System.out.println("source after mutations: " + source);

        List<String> independent = new ArrayList<>(source);
        independent.add("Minh");

        System.out.println("source after copy edit: " + source);
        System.out.println("editable copy: " + independent);

        List<String> unmodifiableView =
                Collections.unmodifiableList(source);
        List<String> snapshot = List.copyOf(source);

        source.add("Hoa");

        System.out.println("view after source add: " + unmodifiableView);
        System.out.println("snapshot after source add: " + snapshot);

        try {
            unmodifiableView.add("X");
        } catch (UnsupportedOperationException ex) {
            System.out.println("view add: unsupported");
        }

        try {
            snapshot.add("X");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot add: unsupported");
        }

        source.add("Vy");
        List<String> sub = source.subList(1, 3);
        sub.set(0, "Linh");

        System.out.println("source after subList.set: " + source);

        List<String> upper = source.stream()
                .map(String::toUpperCase)
                .sorted()
                .toList();

        System.out.println("new upper list: " + upper);
        System.out.println("source after stream: " + source);

        try {
            upper.add("X");
        } catch (UnsupportedOperationException ex) {
            System.out.println("stream.toList add: unsupported");
        }

        Map<String, Integer> counts = new LinkedHashMap<>();
        counts.put("dev", 1);
        Set<String> keys = counts.keySet();
        counts.put("ops", 2);
        keys.remove("dev");

        System.out.println("map after keySet.remove: " + counts);

        Person p = new Person("An");
        List<Person> people = new ArrayList<>(List.of(p));
        List<Person> shallowCopy = List.copyOf(people);

        p.name = "An updated";
        people.add(new Person("Binh"));

        System.out.println("original people: " + people);
        System.out.println("shallow copy: " + shallowCopy);
        System.out.println("nullable stream list: "
                + Stream.of("A", null).toList());
    }
}
~~~

Compile and run:

~~~bash
javac CollectionMutationVsResultDemo.java
java CollectionMutationVsResultDemo
~~~

**Exact stdout:**

~~~text
source after filter: [ Lan , Binh, An, Binh]
new filtered list: [Binh, Binh]
source after mutations: [An, Lan]
source after copy edit: [An, Lan]
editable copy: [An, Lan, Minh]
view after source add: [An, Lan, Hoa]
snapshot after source add: [An, Lan]
view add: unsupported
snapshot add: unsupported
source after subList.set: [An, Linh, Hoa, Vy]
new upper list: [AN, HOA, LINH, VY]
source after stream: [An, Linh, Hoa, Vy]
stream.toList add: unsupported
map after keySet.remove: {ops=2}
original people: [An updated, Binh]
shallow copy: [An updated]
nullable stream list: [A, null]
~~~

### Explanation of Key Results

1. **filter + collect(toCollection)** creates a new List containing [Binh, Binh]. The source List still retains four elements.
2. **removeIf**, **replaceAll**, and **sort** sequentially mutate the source List: removing Binh, trimming whitespace, and sorting to yield [An, Lan].
3. **new ArrayList<>(source)** creates a new List structure. Adding Minh to the copy does not add Minh to the source.
4. **Collections.unmodifiableList(source)** returns a view that disallows modification through the view, yet **source.add("Hoa")** makes Hoa visible through the view.
5. **List.copyOf(source)** produces an unmodifiable result that does not reflect subsequent structural changes to the copied source. Snapshot remains [An, Lan].
6. **subList** is a view linked to the original List: calling **sub.set(0, "Linh")** changes source from Lan to Linh.
7. **stream().map().sorted().toList()** creates an unmodifiable result List; source remains [An, Linh, Hoa, Vy].
8. **keySet** is a view of the Map. Calling **keys.remove("dev")** removes the dev key from the original Map.
9. **List.copyOf(people)** only creates a shallow copy: it does not pick up Binh when the source List adds an element, yet still sees Person "An updated" because both Lists hold a reference to the same Person.
10. **Stream.toList()** can contain null, unlike **List.copyOf** and **Collectors.toUnmodifiableList** which reject null.

The sample runs on Java 17+ with no external library dependencies. Sections using Streams and basic mutators apply to Java 8 as well; newer APIs are marked with their specific versions.

## 6. Structural Copy: How Independent Is new ArrayList<>(source)?

The following snippet creates two structurally distinct Lists:

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("An", "Binh"));

List<String> copy = new ArrayList<>(source);

copy.add("Chi");    // source is still [An, Binh].
source.remove("An"); // copy is still [An, Binh, Chi].
~~~

This is a **shallow copy**:

- Adding, removing, or replacing **list slots/elements** on one side does not alter the structure of the other.
- Elements that are reference objects **are not deep-copied**. Both Lists can hold the same mutable objects.
- With immutable **String**, this example can easily feel like the two copies are completely independent; with mutable objects, you must distinguish carefully.

Example with a mutable object:

~~~java
// Suppose Employee is a class with a mutable name.
List<Employee> source = ...;
List<Employee> copy = new ArrayList<>(source);

copy.get(0).setName("Changed");
// If both Lists reference the same Employee, the source also observes
// the changed name, even though the List structures are two separate instances.
~~~

This is **illustrative code** depending on an application-defined Employee class. If you need a **deep copy**, construct new elements and copy the required fields according to business contracts. There is no universal deep copy guaranteed by **new ArrayList<>(source)** or **List.copyOf**.

## 7. Unmodifiable Does Not Mean Deeply Immutable Data

Three concepts must be kept distinct:

- **Unmodifiable List:** disallows mutators from directly changing the List's structure through that reference.
- **Unmodifiable view:** disallows modification through the view, yet reads directly from a backing Collection; changes to the backing Collection can appear in the view.
- **Immutable value graph:** not only the outer structure but also internal values cannot change in any observable way; requires proper data type design and copying.

### Collections.unmodifiableList — View, Not Snapshot

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> readOnlyView =
        Collections.unmodifiableList(source);

source.add("B");

System.out.println(readOnlyView); // [A, B]
~~~

You cannot call **readOnlyView.add(...)**, yet the source can still be modified through another reference. This fits when you want to provide a read-only window onto state updated under controlled management. **Unsuitable** when the requirement is a stable snapshot that does not reflect future changes.

### List.copyOf — Unmodifiable Structural Snapshot

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(source);

source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]
~~~

**List.copyOf** (Java 10+) returns an unmodifiable List, rejects null, and does not reflect subsequent structural changes of the copied Collection. **List.copyOf** may reuse an instance that is already suitably unmodifiable rather than creating a new object; do not rely on reference identity or assume a new allocation always happens.

If elements are mutable objects, mutating **the element itself** can show up in both the source and the snapshot. For a deeply immutable snapshot, choose immutable elements or deep-copy according to the data domain.

### List.of — Creating an Unmodifiable List

~~~java
List<String> names = List.of("An", "Binh"); // Java 9+
~~~

**List.of** returns an unmodifiable List and rejects null; it is not an API introduced in Java 8. Supplied elements may still be mutable objects, so there is no guarantee of deep immutability.

## 8. Stream Result Creation: Distinguish Three Ways to Collect

### 8.1. Collectors.toCollection(ArrayList::new) — Want a Mutable List

~~~java
List<String> result = source.stream()
        .filter(s -> !s.isBlank())
        .collect(Collectors.toCollection(ArrayList::new));

result.add("New"); // Allowed because the result is an ArrayList.
~~~

**String.isBlank()** was added in Java 11; if the project must run on Java 8, replace the predicate with a compatible condition such as **!s.trim().isEmpty()**, noting differences in Unicode whitespace according to data specifications.

**Collectors.toCollection(ArrayList::new)** has existed since Java 8, letting you explicitly specify the Collection type to create. It does not mutate the source Collection if mappers/predicates have no side effects.

### 8.2. Collectors.toList() — Do Not Assume Mutability

~~~java
List<String> result = source.stream()
        .filter(s -> !s.isEmpty())
        .collect(Collectors.toList());
~~~

**Collectors.toList()** is a Java 8 collector. The API does not guarantee the implementation type, mutability, thread safety, or serializability of the returned List. Do not write business code assuming a specific JDK currently happens to return an ArrayList.

If you definitely need a mutable List, choose **toCollection(ArrayList::new)**.

### 8.3. Stream.toList() — Unmodifiable, Java 16+

~~~java
List<String> result = source.stream()
        .filter(s -> !s.isEmpty())
        .toList(); // Java 16+
~~~

**Stream.toList()** is a terminal operation returning a List that does not support direct modification. It makes no promise about concrete List type and may return a value-based instance; do not use **==**, identity hash, or synchronization on the result to drive business logic.

**Stream.toList() can contain null**; by contrast, **Collectors.toUnmodifiableList()** (Java 10+) and **List.copyOf(...)** reject null elements.

For Java 8 compatibility, use **collect(Collectors.toList())** when you do not need a Collection type commitment, or **toCollection(ArrayList::new)** when you need a mutable ArrayList. Do not convert those two to Stream.toList() without checking whether callers continue to call add/remove.

## 9. Views Can Cause Changes on One Side to Appear on the Other

### 9.1. List.subList Is a View Backed by the Source List

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("A", "B", "C", "D"));

List<String> middle = names.subList(1, 3); // [B, C]
middle.set(0, "X");

System.out.println(names); // [A, X, C, D]
~~~

**subList** does not copy elements on its own. Modifying through the view can mutate the original List. If the original List is **structurally modified outside subList** while the view is still used, the List contract states that view semantics can become undefined; with ArrayList in practice you may encounter ConcurrentModificationException. Do not rely on that error as a synchronization mechanism.

To slice a portion into a **separate structural copy**, write:

~~~java
List<String> middleCopy =
        new ArrayList<>(names.subList(1, 3));
~~~

### 9.2. Arrays.asList Is a Fixed-Size List Backed by an Array

~~~java
String[] data = {"A", "B"};
List<String> view = Arrays.asList(data);

view.set(0, "X");
System.out.println(Arrays.toString(data)); // [X, B]

// view.add("C") throws UnsupportedOperationException.
~~~

**Arrays.asList(array)** is a fixed-size List backed by the array. **set** can replace elements, while **add/remove** changing size cannot. Nor is it an **ArrayList** that copies data.

### 9.3. Map.keySet, values, and entrySet Are Views

~~~java
Map<String, Integer> counts = new LinkedHashMap<>();
counts.put("dev", 1);
counts.put("ops", 2);

Set<String> keys = counts.keySet();
keys.remove("dev");

System.out.println(counts); // {ops=2}
~~~

Modifying through the **keySet** view can mutate the Map itself. **values()** and **entrySet()** are also views attached to the Map, supporting operations per the Map type and contract. Do not call them copies simply because the return type is Set or Collection.

For structural independence, you can create **new HashSet<>(map.keySet())** or **new ArrayList<>(map.values())**. These copies are still shallow if values are mutable objects.

## 10. Collections Do Not Necessarily Permit Every Mutator

The Java Collections Framework has optional mutating methods. A variable declared as **List<String>** does not tell you for sure whether that List can be modified:

~~~java
List<String> editable = new ArrayList<>();
List<String> fixedSize = Arrays.asList("A", "B");
List<String> unmodifiable = List.of("A", "B"); // Java 9+
~~~

| Object | add/remove | set | Changes Through Another Source |
| --- | --- | --- | --- |
| Ordinary ArrayList | Yes | Yes | Aliases to the same object see changes |
| Arrays.asList(array) | No (changes size) | Yes | Array and List see each other's changes |
| Collections.unmodifiableList(source) | Not via view | Not via view | Yes, as source may still be mutated |
| List.of(...) | No | No | Does not mutate List structure; mutable elements can still change |
| List.copyOf(source) | No | No | Source structural changes do not show up on snapshot |
| Stream.toList() | No | No | Result is unmodifiable; does not become a view of source |

**Do not use UnsupportedOperationException as a normal control-flow strategy.** Choose the appropriate Collection creation API at component boundaries: if mutation is needed, create a mutable copy; if sharing read-only data, clarify whether a view or a snapshot is intended.

## 11. Mutating a Map vs. Creating a New Result Map

The same principles apply to Map:

~~~java
Map<String, Integer> source = new HashMap<>();
source.put("dev", 2);
source.put("ops", 3);

source.replaceAll((key, count) -> count * 2);
// Source is directly mutated: dev=4, ops=6.
~~~

If you want to build a separate result Map:

~~~java
Map<String, Integer> result = source.entrySet().stream()
        .collect(Collectors.toMap(
                Map.Entry::getKey,
                e -> e.getValue() * 2));
~~~

This is a Java 8+ illustrative snippet using **Collectors.toMap** to create a result Map. **toMap** does not guarantee Map type or key order by default; to choose the Map type, use the overload taking a suitable mapFactory. If keyMapper can produce duplicate keys, define a merge function or understand that the overload without a merge function throws an error.

**Map.copyOf(map)** (Java 10+) produces an unmodifiable Map that does not reflect subsequent structural changes of the source, yet does not deep-copy mutable value objects. **Collections.unmodifiableMap(map)** is a read-only view linked to the original Map. The choice depends on business semantics, just like List.

## 12. Mutating a Collection During Traversal: Common Pitfalls

### 12.1. for-each Loop and Direct Removal

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));

// DO NOT remove directly inside for-each:
// for (String s : names) {
//     if (s.equals("Binh")) names.remove(s);
// }
~~~

With ArrayList, structurally modifying the Collection outside the active Iterator while traversing can cause **ConcurrentModificationException**. However, fail-fast is a **best effort** detection mechanism, not a concurrency-safety guarantee.

Right way when you want to mutate the source:

~~~java
names.removeIf("Binh"::equals); // [An, Chi]
~~~

Or if logic requires an Iterator, use **Iterator.remove()** properly per contract on a supporting Collection:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("Chi")) {
        iterator.remove();
    }
}
~~~

Right way when you do not want to mutate the source:

~~~java
List<String> withoutBinh = names.stream()
        .filter(s -> !s.equals("Binh"))
        .collect(Collectors.toCollection(ArrayList::new));
~~~

### 12.2. Mutating Source in parallelStream or Writing to a Shared List

~~~java
List<Integer> shared = new ArrayList<>();

// DO NOT use this pattern:
source.parallelStream().forEach(item -> {
    shared.add(item.length()); // Writing to a shared ArrayList: race risk.
});
~~~

This illustrative snippet assumes source has String elements. **ArrayList does not support unsynchronized concurrent adds**. Do not mutate a Collection being traversed by a Stream and do not use shared mutable variables inside parallel stream lambdas.

Replace with a collector:

~~~java
List<Integer> lengths = source.parallelStream()
        .map(String::length)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

The collector combines results per contract instead of having workers write into the same ArrayList. Even so, **mapper execution order** across threads can differ from encounter order, so avoid side effects depending on scheduling.

### 12.3. Copying Before Modifying

If a method's job is to "produce a normalized result" without touching `source`:

~~~java
static List<String> sortedTrimmedCopy(
        Collection<String> source) {
    return source.stream()
            .map(String::trim)
            .sorted()
            .collect(Collectors.toCollection(ArrayList::new));
}
~~~

This is a complete illustrative method requiring imports for **Collection, List, ArrayList, Collectors**. The function only reads Strings and returns a mutable ArrayList without calling mutators on the input Collection. If the source contains null, the mapper must be adjusted per business null rules.

## 13. When Should You Mutate the Source?

**Mutating the source** can be reasonable when:

- Your API **is permitted** to alter the passed Collection, documented clearly by the method's name/contract.
- The Collection is mutable and not shared with other components needing old values.
- No active iterator/view depends on the old structure in an incompatible way.
- You want to avoid allocating a new container when there is no need to retain two states.
- Clear synchronization and ownership rules exist if multiple threads access it.

Example of a method that intentionally mutates a List:

~~~java
static void normalizeInPlace(List<String> names) {
    names.replaceAll(String::trim);
    names.removeIf(String::isEmpty);
    names.sort(Comparator.naturalOrder());
}
~~~

This illustrative method requires a mutable List containing no nulls; it works with ArrayList. The name **InPlace** clearly signals to callers that the input will be modified.

**Do not mutate a caller's Collection by default** in a method named like a pure query. If mutation is necessary, reflect it in the contract or return a new result to avoid unexpected side effects.

## 14. When Should You Create a New Result?

**Creating a new result** is usually reasonable when:

- You want to preserve input data for comparison, auditing, or reuse.
- Multiple components read the source and should not suffer unexpected mutations.
- You are building a filtering, mapping, sorting, or grouping pipeline as needed.
- You need to clarify whether the output is modifiable or unmodifiable.
- You want to test the method by comparing input before and after.

~~~java
static List<String> normalizedCopy(
        Collection<String> names) {
    return names.stream()
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .sorted()
            .collect(Collectors.toCollection(ArrayList::new));
}
~~~

If you do not want recipients to modify the output and the project uses Java 16+, you can use **stream().map(...).sorted().toList()**. If the source contains mutable objects and deep state preservation is required, creating a new List **is not enough**; you need proper element types or deep copying.

**Cost:** creating a new List/Map uses extra memory and increases allocation pressure, especially on large datasets. Mutation can be cheaper, yet risks side effects and makes preserving data versions harder. Choose according to contract and real benchmarks when performance matters.

## 15. Java Version and Null Pitfalls

| API | Available Since | Notes Still Applicable |
| --- | --- | --- |
| Collection.removeIf | Java 8 | Mutates source if supported |
| List.replaceAll, List.sort | Java 8 | Mutates input List |
| Stream.filter/map/sorted/collect | Java 8 | Builds pipeline; terminal collector materializes |
| Collectors.toList / toCollection | Java 8 | toList does not guarantee mutability; toCollection lets you pick type |
| Collections.unmodifiableList | Pre-Java 8, still current | Unmodifiable view, not a copy |
| List.subList | Pre-Java 8, still current | View linked to backing List |
| List.of | Java 9 | Unmodifiable List, rejects null |
| List.copyOf | Java 10 | Unmodifiable structural snapshot; rejects null |
| Collectors.toUnmodifiableList | Java 10 | Unmodifiable, rejects null |
| String.isBlank | Java 11 | Checks blank strings per the API's Unicode definition |
| Stream.toList | Java 16 | Unmodifiable List, allows null |
| Map.copyOf | Java 10 | Unmodifiable Map, structural snapshot, rejects null |

**Do not assume Java 8 is the final version of related APIs.** A lesson in a Java 8 module can explain modern options from Java 10/16, but must state version requirements explicitly so code does not silently fail when compiled on JDK 8.

### Null Must Be Handled According to Contract

~~~java
List<String> withNull = new ArrayList<>(
        Arrays.asList("A", null));

List<String> editableCopy = new ArrayList<>(withNull);
// Can contain null.

List<String> streamResult = withNull.stream().toList();
// Java 16+: can also contain null.

// List.copyOf(withNull) throws NullPointerException.
// withNull.stream().collect(Collectors.toUnmodifiableList())
// also throws NullPointerException (Java 10+).
~~~

The example above consists of illustrative snippets for each API; lines that throw errors are commented out. These outcomes do not imply that an unmodifiable List in general must accept null. **Each API has its own contract.**

## 16. Process for Determining Whether a Call Mutates the Source

When reading Collection code, check in order:

1. **Identify data ownership:** where does the List/Set/Map come from, and who else holds a reference?
2. **Check whether the API is a mutator:** add, remove, removeIf, clear, replaceAll, sort, put, compute... are signs to inspect.
3. **Check whether the output is a new Collection or a view:** new ArrayList and collect(toCollection) typically create a separate container; subList and unmodifiableList can be views.
4. **Check element mutability:** shallow copies can share objects; setName inside a mapper still mutates the original object.
5. **Check API version and mutability permissions:** List.of/copyOf/toList behave differently from ArrayList and span different Java versions.
6. **Check thread safety:** is the Collection used by multiple threads or parallelStream? Are there side effects on shared data?
7. **Write a test proving the contract:** capture source contents before the call, invoke the method, compare source afterward, and mutate result separately to verify whether structural changes propagate.

Do not use a single test on ArrayList as proof that every implementation of the Collection interface shares the same behavior. The Java Collections Framework includes mutable collections, fixed-size lists, unmodifiable collections, and views.

## 17. Practice Exercises with Solutions

### Exercise 1 — Filtering Elements While Keeping the Source Intact

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));
List<String> result = source.stream()
        .filter(s -> !s.equals("Binh"))
        .collect(Collectors.toCollection(ArrayList::new));
~~~

**Answer:** source remains [An, Binh, Chi], result is [An, Chi]. Result is a new mutable ArrayList; source structure is unchanged.

### Exercise 2 — removeIf or filter When Actual Removal Is Required?

If the function's contract is to remove invalid elements from the passed List itself, use **removeIf** (when the List is allowed to be modified). If the contract requires returning a valid list without modifying the input, use **filter + collect**. The two approaches are not equivalent in side effects.

### Exercise 3 — Is an Unmodifiable View a Snapshot?

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");
~~~

**Answer:** view sees [A, B] even though view.add cannot be called. Because view is backed by source, it is not an independent snapshot.

### Exercise 4 — Is Copying a List of Mutable Person Objects a Deep Copy?

**Answer:** Not yet. **new ArrayList<>(people)** and **List.copyOf(people)** only copy the structure holding references. If a setter is called on the same Person, both Lists observe the new state. A deep copy requires creating new Person instances per business rules, or using immutable data types.

### Exercise 5 — Why Does Calling add on stream.toList() Fail?

**Answer:** **Stream.toList()** from Java 16 returns a List that does not support mutators, so add throws UnsupportedOperationException. If a mutable result is needed, use **collect(Collectors.toCollection(ArrayList::new))**.

### Exercise 6 — Does Calling subList Automatically Create a Separate List?

**Answer:** No. **subList** returns a view; set/remove/add through the view when supported can mutate the source List. To slice out a copy, use **new ArrayList<>(source.subList(a, b))**.

### Exercise 7 — How to Get a Sorted Result in Java 8 Without Mutating the Source?

~~~java
List<String> sorted = source.stream()
        .sorted()
        .collect(Collectors.toCollection(ArrayList::new));
~~~

**Answer:** source is not sorted in place. **List.sort** or **Collections.sort** are the operations that mutate source.

### Exercise 8 — Can You Rely on ConcurrentModificationException to Always Detect Invalid Mutation?

**Answer:** No. Fail-fast is best effort and does not replace synchronization. To remove during iteration, use **Iterator.remove** per contract or **removeIf**; to produce a separate result, use Stream and a collector. With true concurrency, choose an appropriate data structure / synchronization mechanism.

## 18. Summary

1. **Mutation alters the passed Collection**: add, removeIf, replaceAll, sort, put... If data is shared, parties holding the same reference will observe the changes.
2. **Stream.filter/map/sorted do not automatically mutate the source**; producing a result Collection requires a terminal operation like collect or Stream.toList. Mappers with side effects can still mutate objects or the source — avoid this when unauthorized.
3. **new ArrayList<>(source)** and **Collectors.toCollection(ArrayList::new)** create a separate, mutable result structure, though they only shallow-copy element references.
4. **Collections.unmodifiableList(source)** is a read-only view, not a snapshot; **List.subList** and **Map.keySet** can also remain linked to the source.
5. **List.copyOf** (Java 10+) provides an unmodifiable structural snapshot; **Stream.toList** (Java 16+) is also unmodifiable but has different null rules.
6. **Collectors.toList does not guarantee mutability**; if you definitely need to add/remove on the output, use toCollection with a concrete List type.
7. When deciding, clarify ownership, API contract, need to preserve original data, shallow/deep copy, null handling, Java version, thread safety, and memory cost.

### Official Documentation Still Applicable

- Java SE 25 — **Collection**: optional operations, unmodifiable views, and Collection contract: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html
- Java SE 25 — **List**: sort, replaceAll, subList, List.of, List.copyOf: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html
- Java SE 25 — **Collections**: unmodifiableList, sort, and utility methods: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html
- Java SE 25 — **Stream**: filter/map/sorted/toList, non-interference: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Java SE 25 — **Collectors**: toList, toCollection, toUnmodifiableList, toMap: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- Java SE 25 — **Map**: views and mutator methods: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html
