# Collections.addAll with Varargs

## 1. Context and objectives

Java 5 added generics and varargs, and also provided many utilities in `java.util.Collections` for working with collections. A method that remains very useful in modern Java is **`Collections.addAll(Collection<? super T> c, T... elements)`**: adding a group of elements to an existing collection by passing individual arguments directly or passing an array.

For example, instead of writing multiple `list.add(...)` calls, we can write:

```java
List<String> names = new ArrayList<>();
Collections.addAll(names, "An", "Bình", "Chi");
```

This method is small yet combines several concepts that need to be understood accurately: the generic type `T`, the `? super T` wildcard, varargs `T...`, the boolean return value, and the destination collection's element-addition rules.

After this lesson, you will be able to:

- Use `Collections.addAll` to add multiple elements into a `List`, `Set`, or `Queue`.
- Distinguish passing individual arguments, passing an array, an empty array, and a `null` array.
- Understand the return value and the effect of duplicate elements.
- Choose the right destination collection based on `null` policy, ordering, and mutability.
- Identify error cases, partial updates, and synchronization limitations.

## 2. Signature and meaning of each part

The method has the generic signature:

```java
public static <T> boolean addAll(
        Collection<? super T> c,
        T... elements)
```

| Component | Meaning |
| --- | --- |
| `<T>` | Type variable used to link the element type with the destination collection. |
| `Collection<? super T> c` | Collection receiving elements; the collection's element type must be `T` or a supertype of `T`. |
| `T... elements` | Variable number of `T` arguments; inside the method, varargs is represented as a `T[]` array. |
| `boolean` | `true` if the collection changed because at least one element was added; `false` if there was no change. |

`? super T` is a **lower-bounded wildcard**. It allows adding an object of type `T` into a collection whose element type is `T` or a supertype of `T`, because that collection can accept that value.

Example:

```java
List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

Collections.addAll(integers, 1, 2, 3);
Collections.addAll(numbers, 1, 2, 3);
Collections.addAll(objects, 1, 2, 3);
```

All three calls are valid. The `int` values are boxed into `Integer`; `Integer` is a `Number` and also an `Object`.

Conversely, the following call is invalid:

```java
List<Integer> integers = new ArrayList<>();
// Không biên dịch: Double không thể thêm vào List<Integer>.
// Collections.addAll(integers, 1, 2.5);
```

`? super T` does not mean the destination collection accepts every data type. It only widens acceptance **toward supertypes of T**, while still preserving type safety.

## 3. Passing individual elements and passing an array

### 3.1. Passing arguments directly

```java
List<String> permissions = new ArrayList<>();

boolean changed = Collections.addAll(
        permissions,
        "READ",
        "WRITE",
        "EXPORT");

System.out.println(changed);     // true
System.out.println(permissions); // [READ, WRITE, EXPORT]
```

The compiler packs the arguments into the corresponding varargs array. The method adds each element sequentially to the destination collection in argument order. The destination collection determines the order observed afterward: `ArrayList` preserves insertion order, `LinkedHashSet` preserves insertion order of unique elements, while `PriorityQueue` organizes by comparator.

### 3.2. Passing an existing array

Because `T...` corresponds to a `T[]` array parameter inside the method, an array can be passed directly:

```java
String[] defaults = {"READ", "WRITE", "AUDIT"};

List<String> permissions = new ArrayList<>();
Collections.addAll(permissions, defaults);

System.out.println(permissions); // [READ, WRITE, AUDIT]
```

Here the `defaults` array is used as the **varargs array containing the elements to add**. The method does not add the array object itself as a single element; it adds each string in the array to the collection.

The source array is not modified:

```java
String[] defaults = {"READ", "WRITE"};
List<String> permissions = new ArrayList<>();

Collections.addAll(permissions, defaults);
permissions.add("ADMIN");

System.out.println(permissions); // [READ, WRITE, ADMIN]
System.out.println(defaults.length); // 2
```

### 3.3. Passing no elements

```java
List<String> names = new ArrayList<>();
boolean changed = Collections.addAll(names);

System.out.println(changed); // false
System.out.println(names.size()); // 0
```

A call with no varargs arguments corresponds to an empty array. No elements are added, so the collection does not change and the result is `false`.

### 3.4. An empty array passed explicitly

```java
String[] empty = {};
List<String> names = new ArrayList<>();

boolean changed = Collections.addAll(names, empty);
System.out.println(changed); // false
```

The result is the same as passing no elements: the collection is unchanged. Distinguish an empty array from a `null` array, because an empty array is a valid array object whereas a `null` array cannot be traversed.

## 4. Return value: did it change or not?

`Collections.addAll` returns `true` if the destination collection changed as a result of adding at least one element; otherwise, it returns `false`. This is **not the count of added elements**.

With `List`, duplicate elements are still added at separate positions:

```java
List<String> names = new ArrayList<>();

boolean first = Collections.addAll(names, "An", "Bình", "An");
boolean second = Collections.addAll(names, "An");

System.out.println(first);  // true
System.out.println(second); // true: List thêm một phần tử nữa
System.out.println(names);  // [An, Bình, An, An]
```

With `Set`, duplicate elements do not change the set:

```java
Set<String> roles = new HashSet<>();

boolean first = Collections.addAll(roles, "ADMIN", "AUDITOR");
boolean second = Collections.addAll(roles, "ADMIN", "SUPPORT");

System.out.println(first);  // true
System.out.println(second); // true: SUPPORT được thêm
System.out.println(roles.size()); // 3
```

If all passed elements already exist in the `Set`, the result is `false`:

```java
boolean changed = Collections.addAll(roles, "ADMIN", "AUDITOR");
System.out.println(changed); // false nếu cả hai đã tồn tại
```

To know the number of genuinely new elements added to a `Set`, you can compare the size before and after, provided no other thread concurrently modifies the set:

```java
int before = roles.size();
Collections.addAll(roles, "ADMIN", "SUPPORT", "OWNER");
int added = roles.size() - before;
```

In a concurrent environment, reading size before/after does not automatically form an atomic measurement for this call alone.

## 5. The destination collection determines behavior

`Collections.addAll` does not define storage policies itself. It calls the destination collection's add operation, so ordering, duplicates, `null`, capacity limits, and mutability all depend on that collection.

| Destination collection | Behavior to remember |
| --- | --- |
| `ArrayList` | Allows duplicate elements and `null`; preserves insertion order. |
| `LinkedHashSet` | Eliminates duplicates according to `equals`; preserves insertion order of unique elements; allows `null`. |
| `HashSet` | Eliminates duplicates; does not guarantee iteration order; allows one `null` element. |
| `TreeSet` | Maintains order by comparator/natural ordering; `null` elements are usually rejected with natural ordering and can only be handled if the comparator explicitly supports them. |
| `ArrayDeque` | Double-ended queue, does not allow `null`; order depends on add and remove operations. |
| `PriorityQueue` | Orders elements by priority upon retrieval; does not allow `null`; iterator does not guarantee priority order. |
| Unmodifiable collection | Adding may throw `UnsupportedOperationException`. |

Example adding to `LinkedHashSet`:

```java
Set<String> uniqueNames = new LinkedHashSet<>();
Collections.addAll(uniqueNames, "An", "Bình", "An", "Chi");

System.out.println(uniqueNames); // [An, Bình, Chi]
```

The second `"An"` argument does not change the set because an equal element is already present. The return result is still `true` because `"Bình"` and `"Chi"` were added.

With `PriorityQueue`, `Collections.addAll` only puts the elements into the heap:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
Collections.addAll(queue, 8, 2, 5);

System.out.println(queue.peek()); // 2
while (!queue.isEmpty()) {
    System.out.print(queue.poll() + " ");
}
// 2 5 8
```

Do not infer that the queue's iterator or `toString()` will display elements in the order `2, 5, 8`. Element retrieval rules are determined by `PriorityQueue`.

## 6. `null` rules: the varargs array vs. elements inside

There are two different situations:

- **The varargs array is `null`:** the method has no array to traverse; the call throws `NullPointerException`.
- **An element inside the array is `null`:** the method tries to add that element; success or failure depends on the destination collection.

Example with `ArrayList`:

```java
List<String> values = new ArrayList<>();

Collections.addAll(values, (String) null);
System.out.println(values.size()); // 1
System.out.println(values.get(0) == null); // true
```

Casting `(String) null` clearly expresses the intent to pass **one `null` element**. `ArrayList` allows this value.

If a `null` array is passed:

```java
List<String> values = new ArrayList<>();
String[] input = null;

// Ném NullPointerException khi phương thức duyệt mảng varargs.
// Collections.addAll(values, input);
```

When wanting to be explicit, you can write `Collections.addAll(values, (String[]) null)`. This is the case of **a null varargs array**, which differs from `(String) null`.

For collections that do not accept `null`, a `null` element will cause an error:

```java
Queue<String> queue = new ArrayDeque<>();

// ArrayDeque không cho phép null:
// Collections.addAll(queue, "A", null, "B");
```

Do not assume `Collections.addAll` will skip `null` or replace a `null` array with an empty array. If input data can be missing, define a clear policy on the caller side:

```java
String[] input = loadOptionalNames();
if (input != null) {
    Collections.addAll(values, input);
}
```

The snippet above chooses the policy of skipping the entire list if the array is `null`. If `null` is invalid data, report an error with `Objects.requireNonNull(input, "input")` rather than silently skipping it.

## 7. Comparing `Collections.addAll` with `Collection.addAll`

The two methods have similar names but accept different inputs:

| Method | Input type | How to use |
| --- | --- | --- |
| `Collections.addAll(collection, e1, e2, ...)` | Varargs elements `T...` | Add elements listed directly or taken from an array. |
| `collection.addAll(otherCollection)` | A `Collection<? extends E>` | Add all elements from a source collection. |

If you already have a source collection, using `collection.addAll(source)` is natural:

```java
List<String> source = List.of("READ", "WRITE");
List<String> target = new ArrayList<>();

target.addAll(source);
```

If you have an array or a group of discrete values, `Collections.addAll` is convenient:

```java
String[] defaults = {"READ", "WRITE"};
List<String> target = new ArrayList<>();

Collections.addAll(target, defaults);
Collections.addAll(target, "EXPORT", "AUDIT");
```

Another way is using `target.addAll(Arrays.asList(array))`:

```java
String[] defaults = {"READ", "WRITE"};
List<String> target = new ArrayList<>();
target.addAll(Arrays.asList(defaults));
```

Both ways of adding an array have the same goal for ordinary destination collections. The JDK documentation describes `Collections.addAll` as behaving identically to `c.addAll(Arrays.asList(elements))` and often being faster in many implementations, especially when the number of elements is small. When you only need to add a group of elements from an array, `Collections.addAll` avoids creating an intermediate list in application code.

### `Arrays.asList` does not create a resizable `ArrayList`

`Arrays.asList(array)` returns a fixed-size list backed by the source array. You can replace an element at a position, but cannot add or remove elements on that list:

```java
String[] array = {"A", "B"};
List<String> fixedSize = Arrays.asList(array);

fixedSize.set(0, "X"); // Hợp lệ, thay đổi mảng nguồn
// fixedSize.add("C"); // UnsupportedOperationException

List<String> mutable = new ArrayList<>(fixedSize);
mutable.add("C"); // Hợp lệ
```

This difference matters when using `Arrays.asList` as a destination collection. `Collections.addAll` also cannot turn an unmodifiable collection into a modifiable one; the ability to add is still determined by the destination collection.

## 8. Generic type inference and boxing

Because `Collections.addAll` has a generic parameter `T`, the compiler infers the type from the destination collection and the arguments:

```java
List<Number> measurements = new ArrayList<>();

Collections.addAll(measurements, 10, 12.5, 7L);
```

The literals are boxed into `Integer`, `Double`, and `Long` respectively. `Number` is a suitable common type and `List<Number>` can receive each of those objects.

For a collection with a specific element type, arguments must be compatible:

```java
List<Integer> counts = new ArrayList<>();
Collections.addAll(counts, 1, 2, 3); // Hợp lệ

// Không hợp lệ: không thể thêm String vào List<Integer>.
// Collections.addAll(counts, 4, "five");
```

### Primitive arrays are not automatically unpacked into wrapper elements

`T...` is a varargs of a **generic reference type**, because generic type arguments do not accept primitive types. An `int[]` array is not equivalent to `Integer[]`:

```java
int[] raw = {1, 2, 3};
List<Integer> boxed = new ArrayList<>();

// Không biên dịch: int[] không phải Integer[].
// Collections.addAll(boxed, raw);
```

You can add each value using a loop so boxing occurs for each `int`:

```java
for (int value : raw) {
    boxed.add(value);
}
```

Or use a stream specialized for primitive arrays:

```java
List<Integer> boxed = Arrays.stream(raw)
        .boxed()
        .collect(Collectors.toCollection(ArrayList::new));
```

`Arrays.stream(int[])` and `IntStream.boxed()` are standard modern APIs; there is no need to force a primitive array into varargs just to use `Collections.addAll`.

## 9. Unmodifiable collections and exceptions when adding

`Collections.addAll` invokes the add operation on the destination collection. If the collection does not support adding, the operation may throw `UnsupportedOperationException`:

```java
List<String> readOnly = List.of("A", "B");

// Ném UnsupportedOperationException vì List.of trả list không sửa đổi được.
// Collections.addAll(readOnly, "C");
```

If you need a list to which elements can be added, create a modifiable copy:

```java
List<String> mutable = new ArrayList<>(List.of("A", "B"));
Collections.addAll(mutable, "C", "D");
System.out.println(mutable); // [A, B, C, D]
```

### Partial additions may occur before an error arises

`Collections.addAll` is not a transaction. The method adds elements one by one; if an element causes the destination collection to throw an exception, the elements added prior **are not automatically rolled back**.

For example, `ArrayDeque` does not accept `null`:

```java
Deque<String> values = new ArrayDeque<>();

try {
    Collections.addAll(values, "A", "B", null, "C");
} catch (NullPointerException ex) {
    System.out.println(values); // Có thể đã chứa A và B
}
```

When `null` is rejected, earlier additions may have already completed. Do not assume the collection remains in its initial state after an exception. If business logic requires **all or no elements to be added**, validate the data beforehand, or design a transactional operation suited to the collection and business domain.

Other errors also depend on the collection: `ClassCastException` if an element type is not accepted, `IllegalArgumentException` if the collection has specific domain restrictions, or `UnsupportedOperationException` if addition is not supported.

## 10. Thread-safety and synchronization limits

`Collections.addAll` is a utility method; it **does not automatically make the destination collection thread-safe** and does not guarantee the entire group of elements is added as an atomic operation.

- For `ArrayList`, `HashSet`, or `PriorityQueue` shared among multiple threads, an appropriate synchronization mechanism must be used if there is concurrent access where at least one thread modifies.
- For concurrent collections such as `ConcurrentLinkedQueue` or `ConcurrentSkipListSet`, each add operation follows the collection's thread-safety contract; that does not mean the entire `Collections.addAll` call is an atomic batch.
- For synchronized wrappers created by `Collections.synchronizedList(...)`, operations on the wrapper are synchronized per the wrapper's contract; when iterating, you still need to synchronize on the wrapper itself as instructed by the JDK.

Example creating a synchronized list:

```java
List<String> shared = Collections.synchronizedList(new ArrayList<>());
Collections.addAll(shared, "A", "B", "C");

synchronized (shared) {
    for (String value : shared) {
        System.out.println(value);
    }
}
```

The snippet above shows how to iterate a synchronized wrapper according to API rules. If multiple threads need to update a group of elements as a single business unit, **the entire operation region** must be protected with the same lock or an appropriate data design must be used; merely calling `Collections.addAll` is not enough to create a transaction.

## 11. When to use it and when to choose another approach?

| Need | Choice |
| --- | --- |
| Adding several discrete values to an existing collection | `Collections.addAll(collection, a, b, c)`. |
| Adding elements from a reference array | `Collections.addAll(collection, array)`. |
| Merging a source collection into a destination collection | `collection.addAll(source)`. |
| Creating a modifiable list from several initial values | `new ArrayList<>(List.of(...))` in modern Java. |
| Creating a fixed-size list backed by an array | `Arrays.asList(array)`, when that exact semantics is needed. |
| Creating an unmodifiable collection for sharing | `List.of(...)`, `Set.of(...)`, or an appropriate factory; do not call add on that collection. |
| Adding values from `int[]`, `long[]`, or `double[]` | Loop or primitive stream followed by explicit boxing. |
| Adding multiple elements as an atomic transaction | Design your own transaction/synchronization mechanism; `Collections.addAll` does not provide that. |

`Collections.addAll` remains the standard and concise API for appending arrays/varargs to a modifiable collection. There is no need to replace it just because Java added `List.of` factories or Streams; choose based on **data source**, **mutability**, and **destination collection contract**.

## 12. Self-check exercises

**Question 1.** Given `List<String> names = new ArrayList<>()`, what does calling `Collections.addAll(names, "An", "Bình")` return?

**Answer:** `true`, because the list was modified by new elements.

**Question 2.** Given a `Set<String>` that already contains `"ADMIN"`, what does calling `Collections.addAll(set, "ADMIN")` return?

**Answer:** `false`, if no other elements were added; the set did not change.

**Question 3.** How does `Collections.addAll(list, (String[]) null)` differ from `Collections.addAll(list, (String) null)`?

**Answer:** The first case passes a `null` varargs array and throws `NullPointerException`; the latter case passes a single `null` element, succeeding if the collection allows `null`.

**Question 4.** Does `Collections.addAll(numbers, new int[] {1, 2})` automatically box into two `Integer` values?

**Answer:** No. `int[]` is not `Integer[]`; use a loop or `Arrays.stream(...).boxed()`.

**Question 5.** Why does `Collections.addAll(List.of("A"), "B")` fail?

**Answer:** `List.of` creates an unmodifiable list; the add operation throws `UnsupportedOperationException`.

**Question 6.** If `"A"`, `"B"`, `null`, `"C"` are added to an `ArrayDeque`, which elements may remain after the exception?

**Answer:** `"A"` and `"B"` may already have been added before `null` triggers `NullPointerException`; the call has no rollback.

**Question 7.** Does `Collections.addAll` guarantee elements are added as an atomic batch when multiple threads share the collection?

**Answer:** No. Thread-safety and atomicity depend on the collection and the application's synchronization mechanism.

## Key takeaways

`Collections.addAll` takes a `Collection<? super T>` and `T...` elements, making it quick to add individual values or all elements from an array to an existing collection. The `boolean` result indicates whether the collection changed, not the number of elements added. **A `null` varargs differs from a `null` element**, while acceptance of duplicates, `null`, ordering, and modification is decided by the destination collection. The method does not automatically roll back partial additions and does not provide atomic batches across multiple threads. When choosing an API, base it on the source type (array, collection, or primitive array) and the receiving collection's contract.

### References

- [Java SE API — `Collections.addAll`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#addAll(java.util.Collection,T...)): signature, behavior, return value, and performance notes.
- [Java SE API — `Collection.addAll`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html#addAll(java.util.Collection)): adding elements from a source collection.
- [Java SE API — `Arrays.asList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#asList(T...)): fixed-size list backed by an array.
- [Java SE API — `List.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of(E...)): factory for creating unmodifiable lists and `null`-rejection rules.
- [Java Language Specification — Variable Arity Parameters, 8.4.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): varargs parameter declarations.
