# Replacing `collect()` with `toList()` After Checking Every Place the Result Is Modified

Since Java 16, `Stream.toList()` can be used to collect elements into an unmodifiable `List`. Its syntax is shorter than `collect(Collectors.toList())`, but the two calls have different contracts. `Collectors.toList()` does not guarantee whether the resulting list is mutable or unmodifiable; `Stream.toList()` guarantees an unmodifiable list.

Therefore, do not bulk-replace `collect(Collectors.toList())` with `toList()` solely because both return `List<T>`. Before replacing, audit every place that receives and uses the result: direct mutating calls, helper methods that may mutate the list, external APIs expecting editability, and sorting or removal operations. If any consumer requires a mutable list, explicitly create an `ArrayList`.

## 1. Contract differences before replacing

Example using a collector:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .filter(name -> !name.isBlank())
    .collect(Collectors.toList());
```

Example using `Stream.toList()`:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .filter(name -> !name.isBlank())
    .toList();
```

Both expressions have the declared type `List<String>`, yet their contracts differ:

| Criterion | `collect(Collectors.toList())` | `toList()` |
| --- | --- | --- |
| Available since | Java 8 | Java 16 |
| Return type | `List<T>` | `List<T>` |
| Mutability | Not guaranteed by the API | Unmodifiable by contract |
| Implementation class | Not guaranteed by the API | Not guaranteed by the API |
| Calling mutators | Must not assume success | Throws `UnsupportedOperationException` |
| Appropriate purpose | Collecting when only the general `List` contract is needed | Collecting results for reading without structural edits |

Some JDKs commonly implement `Collectors.toList()` using `ArrayList`, but that is an implementation detail. If the program relies on that behavior to mutate the list, switch to an API with an explicit mutable contract before refactoring.

## 2. Why can a direct replacement cause runtime errors?

Old code may be mutating the list after collection:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi").stream()
    .collect(Collectors.toList());

names.add("Dung");
names.sort(String::compareTo);
```

If you only change the terminal operation:

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi").stream().toList();

names.add("Dung"); // UnsupportedOperationException
```

The code can still compile because the static type remains `List<String>`. The failure only surfaces at runtime when execution reaches the mutator. This allows a change to pass compilation yet break an under-tested business flow.

Mutators to search for include:

- `add()`, `addAll()` to add elements.
- `remove()`, `removeAll()`, `retainAll()`, `removeIf()` to remove elements.
- `set()` to replace an element at a position.
- `clear()` to empty the entire list.
- `sort()` and `replaceAll()` to change contents or order.
- `Iterator.remove()`, `ListIterator.add()`, `ListIterator.set()` to mutate via an iterator.
- Mutators on `subList()` or views created from the list.

Search for indirect calls as well. A method accepting `List<T>` might invoke `sort()`, `removeIf()`, or `add()` internally even though its signature does not express mutability.

## 3. Audit all consumers, not just the line creating the stream

The audit must trace the data flow from list creation to every usage site. Example:

```java
import java.util.List;
import java.util.stream.Collectors;

class NameWorkflow {
    static void run(List<String> source) {
        List<String> result = source.stream()
            .map(String::trim)
            .collect(Collectors.toList());

        printNames(result);
        normalizeInPlace(result);
        saveNames(result);
    }

    private static void printNames(List<String> names) {
        names.forEach(System.out::println); // Read-only
    }

    private static void normalizeInPlace(List<String> names) {
        names.replaceAll(String::toUpperCase); // Mutates the list
    }

    private static void saveNames(List<String> names) {
        System.out.println("Name count: " + names.size()); // Read-only
    }
}
```

In this example, `printNames()` and `saveNames()` are read-only. `normalizeInPlace()` modifies each element via `replaceAll()`, so the result must be mutable if the current design is kept.

After auditing, there are two directions:

1. Keep `normalizeInPlace()` and collect into an `ArrayList`.
2. Move `normalizeInPlace()` into a transformation step in the pipeline before `toList()`, if business logic permits.

Example of the second direction:

```java
import java.util.List;

class NameWorkflowWithPipeline {
    static List<String> normalize(List<String> source) {
        return source.stream()
            .map(String::trim)
            .map(String::toUpperCase)
            .toList();
    }
}
```

When all transformations happen before the terminal operation and downstream consumers only read, `toList()` is the right choice.

## 4. Check helper methods and external APIs

Not every place that mutates a list sits next to the `toList()` line. A list can pass through several layers:

```java
import java.util.List;

class DisplayExample {
    static void prepareForDisplay(List<String> names) {
        names.sort(String.CASE_INSENSITIVE_ORDER);
        names.add("(end)");
    }

    static void run() {
        List<String> source = List.of("An", "Bình", "Chi");
        List<String> names = source.stream().toList();
        prepareForDisplay(names); // UnsupportedOperationException
    }
}
```

The signature `prepareForDisplay(List<String>)` does not state that the method is read-only. Read its implementation or API contract documentation. The same rule applies to:

- Third-party libraries that receive a list and sort or normalize it in place.
- Binding frameworks or serializers that may append elements to a passed collection.
- Constructors that store a list and later mutate it.
- Callbacks or listeners that receive a list and are allowed to edit it.
- Code that stores a list in a mutable field and updates it at another time.

If you do not control an external implementation, check its API documentation. If the contract requires a mutable collection, pass a mutable copy rather than passing an unmodifiable result.

## 5. Choose `toList()` when the result only needs to be read

If every consumer only iterates, queries, or displays the result, you can replace with `toList()`:

```java
import java.util.List;

class ReadOnlyNameService {
    static List<String> findNormalizedNames(List<String> source) {
        return source.stream()
            .filter(name -> !name.isBlank())
            .map(String::trim)
            .map(String::toUpperCase)
            .toList();
    }
}
```

Read operations like `get()`, `size()`, `contains()`, iterating with `forEach()`, or creating subsequent streams still work normally. An unmodifiable list clearly signals that consumers must not alter the result structure.

Example of a read-only caller:

```java
import java.util.List;

class ReadOnlyNameClient {
    static void display(List<String> source) {
        List<String> names = ReadOnlyNameService.findNormalizedNames(source);
        names.forEach(System.out::println);
        boolean hasAn = names.contains("AN");
        System.out.println("Has AN: " + hasAn);
    }
}
```

When designing a method returning a read-only list, document in Javadoc that the list is unmodifiable. The `List<T>` type alone does not express mutability.

## 6. Preserve mutability with `Collectors.toCollection(ArrayList::new)`

If a consumer genuinely needs to add, remove, replace, or sort after collecting, specify `ArrayList`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

class EditableNameService {
    static List<String> findNames(List<String> source) {
        return source.stream()
            .map(String::trim)
            .collect(Collectors.toCollection(ArrayList::new));
    }

    static void edit(List<String> source) {
        List<String> editableNames = findNames(source);
        editableNames.add("Dung");
        editableNames.sort(String.CASE_INSENSITIVE_ORDER);
    }
}
```

`Collectors.toCollection(ArrayList::new)` guarantees the target collection is an `ArrayList`, with the mutable behaviors published by `ArrayList`. This is the right choice when mutability is part of the program's requirements.

If you already have a result from `toList()` and only at a later step need to edit it, create a copy:

```java
import java.util.ArrayList;
import java.util.List;

class EditableCopyExample {
    static List<String> createWorkingCopy(List<String> source) {
        List<String> readOnlyNames = source.stream().toList();
        List<String> editableNames = new ArrayList<>(readOnlyNames);
        editableNames.removeIf(String::isBlank);
        editableNames.add("Dung");
        return editableNames;
    }
}
```

Choose direct collection into `ArrayList` if you know upfront the result needs to be mutable. Choose the copy constructor if you already have a list and need a separate working copy. This is a shallow copy; mutable objects inside can still be shared.

## 7. Move list mutations into the pipeline when appropriate

Some post-collection list mutations only serve to transform data. If the same logic can be expressed with intermediate operations, the pipeline is often clearer and avoids an intermediate mutable list.

Before:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

class NormalizeNames {
    static List<String> before(List<String> source) {
        List<String> names = source.stream()
            .collect(Collectors.toCollection(ArrayList::new));

        names.replaceAll(String::trim);
        names.removeIf(String::isBlank);
        names.sort(String.CASE_INSENSITIVE_ORDER);
        return names;
    }
}
```

After:

```java
import java.util.List;

class NormalizeNamesWithStream {
    static List<String> after(List<String> source) {
        return source.stream()
            .map(String::trim)
            .filter(name -> !name.isBlank())
            .sorted(String.CASE_INSENSITIVE_ORDER)
            .toList();
    }
}
```

The second pipeline clearly shows the transformation sequence: normalize, filter, sort, then collect an unmodifiable result. Only refactor this way when the steps have identical semantics to the old logic; if list edits depend on state or require coordination with other data, keep a mutable collection and verify equivalence before refactoring.

## 8. Check generic inference differences when replacing the terminal operation

Beyond mutability, `toList()` and `collect(Collectors.toList())` differ in type inference in certain contexts. `Stream.toList()` returns `List<T>` matching the exact element type of the receiver stream. The generic method `collect()` can infer its result type from the target type.

```java
import java.util.List;
import java.util.stream.Collectors;

class Animal {}
class Dog extends Animal {}

class GenericMigrationExample {
    static List<Animal> collectAnimals(List<Dog> dogs) {
        return dogs.stream()
            .collect(Collectors.toList()); // Compiles thanks to target type inference
    }
}
```

Replaced with:

```java
import java.util.List;

class Animal {}
class Dog extends Animal {}

class GenericMigrationExample {
    static List<Animal> collectAnimals(List<Dog> dogs) {
        return dogs.stream().toList();
        // Compile error: List<Dog> is not List<Animal>
    }
}
```

Generic `List<T>` is invariant in its type parameter. If `List<Animal>` is needed, convert the stream's element type before collecting:

```java
import java.util.List;

class Animal {}
class Dog extends Animal {}

class GenericMigrationExample {
    static List<Animal> collectAnimals(List<Dog> dogs) {
        return dogs.stream()
            .<Animal>map(dog -> dog)
            .toList();
    }
}
```

Or use `List<? extends Animal>` if callers only need to read subtypes. When replacing a collector with `toList()`, recompile to catch cases where target type inference changes.

## 9. Check null policy and data ordering

Do not assume the two APIs are identical apart from mutability. When refactoring, clearly verify whether input data may contain null and whether the pipeline has an encounter order.

- `Stream.toList()` retains null elements emitted by the stream; the list remains unmodifiable.
- `Collectors.toUnmodifiableList()` rejects null with `NullPointerException`.
- `Collectors.toList()` does not promise mutability or a specific implementation class; if code depends on the null behavior of the current implementation, define the null policy explicitly.
- For ordered streams, `toList()` preserves encounter order. If the pipeline calls `unordered()` or the source is unordered, do not test for a fixed order.

Example if you want to drop nulls before collecting:

```java
import java.util.List;
import java.util.Objects;

class NullSafeNames {
    static List<String> collect(List<String> source) {
        return source.stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .toList();
    }
}
```

If you want to reject null, validate explicitly with `Objects.requireNonNull()` or use a collector whose contract rejects null. Do not filter out null if null carries business meaning that must be kept.

## 10. Check the target Java version

`Stream.toList()` was added in Java 16. The project must compile and run on a runtime that includes this API. If the product still supports Java 8 through Java 15, replacing with `toList()` will be incompatible with that baseline.

Check:

- The JDK version used to compile.
- `--release` or toolchain configured in the build.
- The minimum Java version the application commits to supporting at runtime.
- Whether shared modules or libraries must remain compatible with a lower baseline.

For instance, code using `Stream.toList()` cannot compile with `javac --release 15`, because this API did not exist in Java 15. If the baseline is Java 16 or later, you can adopt this API after finishing the consumer audit.

## 11. Update tests to match the new contract

When replacing `collect(Collectors.toList())` with `toList()`, old tests may implicitly assume a mutable result. Review the intent of each test:

- If the method promises a read-only list, verify contents and confirm mutators throw `UnsupportedOperationException`.
- If the method promises a mutable list, verify callers can perform the documented operations and keep mutable collection creation.
- Do not assert internal implementation class names like `ArrayList` unless the contract requires that class.
- Test paths that pass the list to helpers or libraries that mutate data as well.

JUnit 5 example for a read-only result:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class ReadOnlyNamesTest {
    @Test
    void returnsExpectedUnmodifiableList() {
        List<String> result = List.of("An", "Bình", "Chi").stream().toList();

        assertEquals(List.of("An", "Bình", "Chi"), result);
        assertThrows(UnsupportedOperationException.class,
            () -> result.add("Dung"));
    }
}
```

If business tests require mutating the list, test the chosen mutable implementation rather than expecting `toList()` to permit edits.

## 12. Practical migration process

1. **Confirm Java baseline:** ensure all build and runtime environments support Java 16 or later.
2. **Locate all result-creation sites:** identify pipelines using `collect(Collectors.toList())`.
3. **Trace consumers:** check direct mutators, helpers, external APIs, stored fields, and callbacks.
4. **Classify contracts:** read-only, mutable, or requiring a specific collection type.
5. **Choose the replacement:** use `toList()` for read-only results; use `toCollection(ArrayList::new)` or the copy constructor for mutable ones.
6. **Check generics and null handling:** recompile, review target type inference, null policy, and encounter order.
7. **Update tests:** verify contents, mutability, and critical consumers.
8. **Review imports:** remove `Collectors` if unused; keep the import if other collectors are still needed.

| Post-collection need | Choice |
| --- | --- |
| Read-only, iterate, or return a snapshot | `stream.toList()` |
| Add, remove, replace, or sort after collecting | `collect(Collectors.toCollection(ArrayList::new))` |
| Already have a result and need a mutable working copy | `new ArrayList<>(result)` |
| Need another collection implementation | `collect(Collectors.toCollection(factory))` |
| Need to run on Java prior to 16 | Keep a baseline-compatible API, such as an appropriate collector |

## 13. Key takeaways

- `toList()` is not a mutability-equivalent replacement for `collect(Collectors.toList())`.
- Code may compile yet throw `UnsupportedOperationException` at the list-mutation site at runtime.
- Trace every consumer, including helpers and external libraries, before replacing the terminal operation.
- If read-only, `toList()` expresses a clear unmodifiable contract.
- If mutability is needed, specify `ArrayList` via `Collectors.toCollection(ArrayList::new)` or create a copy.
- Verify generic target type inference, null policy, encounter order, and Java baseline.
- Update tests to match the contract the method actually advertises.

Decide based on how the result is used after collection. Only replace with `toList()` when all consumers are compatible with an unmodifiable list. If any site needs mutation, preserve a mutable collection with a clear contract or move transformations into the pipeline before collecting.

## References

- [Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList())
- [Collectors.toList() and toCollection() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
- [ArrayList – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ArrayList.html)
- [Java Language Specification, §4.10 – Subtyping](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.10)
