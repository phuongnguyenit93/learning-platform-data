# Creating a Set with Set.of

Since Java 9, the `Set` interface has provided static factory methods `Set.of(...)` to create a small set with known elements that does not allow structural modification after creation. This API remains supported in modern Java versions, including Java 17 and Java 21.

`Set.of` is suitable when the set represents a fixed collection of values such as access permissions, statuses, days of the week, or allowed codes. The syntax is concise, clearly expresses intent, and avoids creating a `HashSet` and adding elements one by one.

## 1. Syntax and Overloads

You can create an empty Set, a single-element Set, or a Set containing multiple elements:

~~~java
import java.util.Set;

Set<String> empty = Set.of();
Set<String> one = Set.of("READ");
Set<String> permissions = Set.of("READ", "WRITE", "EXPORT");
Set<Integer> levels = Set.of(1, 2, 3, 4);
~~~

The API has overloads accepting 0 to 10 elements and a varargs overload for larger numbers of elements. The compiler selects the appropriate overload based on the number of arguments at the call site.

The element type is usually inferred from the arguments or from the target type:

~~~java
Set<String> names = Set.of("An", "Bình", "Chi");
var codes = Set.of("VN", "JP", "SG");
~~~

In the first example, the element type is `String`. In the second example, `var` infers the type of variable `codes` as `Set<String>`.

If you need to create a set from an array, you can pass the elements via varargs:

~~~java
String[] values = {"RED", "GREEN", "BLUE"};
Set<String> colors = Set.of(values);
~~~

The call above passes the array elements into the factory. If the array contains duplicate elements or `null`, Set creation will fail according to the rules in the following sections.

## 2. The Created Set Is Unmodifiable

The Set returned by `Set.of` is an **unmodifiable Set**. After creation, you cannot add, remove, or replace elements using the Set's mutating methods.

~~~java
Set<String> roles = Set.of("ADMIN", "EDITOR");

roles.add("VIEWER"); // UnsupportedOperationException
~~~

Calling `add` throws `UnsupportedOperationException`. Other mutating operations such as `remove`, `clear`, `removeAll`, `retainAll`, or `addAll` cannot be used to update this Set either.

Two concepts should be distinguished:

- **Unmodifiable:** the caller cannot modify the collection's structure through its API.
- **Mutable:** the collection allows adding or removing elements after creation.

`Set.of` creates an unmodifiable Set. If the business logic requires updating the set, create a mutable copy, for example:

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> fixedRoles = Set.of("ADMIN", "EDITOR");
Set<String> editableRoles = new HashSet<>(fixedRoles);

editableRoles.add("VIEWER");
~~~

Here `fixedRoles` remains unchanged; `editableRoles` is a new `HashSet` that can be updated independently.

Unmodifiable only protects the structure of the Set. If an element inside is a mutable object, the state of that object itself can still change. Therefore, this is neither a deep copy nor a deep immutability mechanism.

## 3. Does Not Accept Duplicate Elements

A Set does not store duplicate elements. However, the `Set.of` factory does not silently deduplicate the argument list. If two elements are equal according to `equals`, the call throws `IllegalArgumentException`.

~~~java
Set<String> values = Set.of("A", "B", "A");
// IllegalArgumentException
~~~

This helps detect problematic input data early. If the initial data might contain duplicates and the goal is deduplication, use an intentional Set creation approach such as:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

List<String> input = List.of("A", "B", "A");
Set<String> uniqueValues = new HashSet<>(input);
~~~

When using `HashSet`, duplicate elements are merged according to Set rules. The iteration order of `HashSet` is also not guaranteed.

For custom objects, `equals` and `hashCode` must be implemented according to their contracts to identify duplicate elements consistently.

## 4. Does Not Accept null

`Set.of` does not allow `null` elements. If any element argument is `null`, the call throws `NullPointerException`.

~~~java
Set<String> values = Set.of("A", null);
// NullPointerException
~~~

This rule applies to both multi-argument overloads and the varargs overload. Validate or normalize input data before calling the factory if the data source may contain `null`.

If the business logic allows `null`, choose a Set implementation suited to that requirement and clearly define the meaning of `null`; `Set.of` cannot be used to represent this case.

## 5. No Guarantee on Iteration Order

`Set` represents a mathematical set, not a list. `Set.of` does not guarantee element order when iterating with a loop, iterator, or stream.

~~~java
Set<String> codes = Set.of("VN", "JP", "SG");

for (String code : codes) {
    System.out.println(code);
}
~~~

Do not rely on the output order of the code above. The order may vary across runs or implementation versions. If the application needs a stable order, use a structure with an ordering contract, such as `List.of` for a fixed list or `LinkedHashSet` when an insertion-ordered Set is needed.

Do not convert a Set to a string and compare results based on display order. When checking contents, use `contains`, `size`, or compare Sets using set semantics.

## 6. Runnable Example with Java 17+

Create the file **SetOfDemo.java**:

~~~java
import java.util.HashSet;
import java.util.Set;

public class SetOfDemo {
    public static void main(String[] args) {
        Set<String> empty = Set.of();
        Set<String> single = Set.of("READ");
        Set<String> permissions = Set.of("READ", "WRITE", "EXPORT");

        System.out.println(empty.size());
        System.out.println(single.contains("READ"));
        System.out.println(permissions.contains("WRITE"));
        System.out.println(permissions.size());

        try {
            permissions.add("ADMIN");
        } catch (UnsupportedOperationException exception) {
            System.out.println("unmodifiable");
        }

        try {
            Set.of("READ", "WRITE", "READ");
        } catch (IllegalArgumentException exception) {
            System.out.println("duplicate rejected");
        }

        try {
            Set.of("READ", null);
        } catch (NullPointerException exception) {
            System.out.println("null rejected");
        }

        Set<String> editable = new HashSet<>(permissions);
        editable.add("ADMIN");
        System.out.println(editable.contains("ADMIN"));
    }
}
~~~

Compile and run:

~~~bash
javac SetOfDemo.java
java SetOfDemo
~~~

Stdout output:

~~~text
0
true
true
3
unmodifiable
duplicate rejected
null rejected
true
~~~

The output does not depend on the Set's iteration order because the program only prints the size, membership check results, and messages after catching exceptions.

## 7. Set.of, HashSet, and Set.copyOf

| Creation method | Mutability | Duplicate element handling | Purpose |
|---|---|---|---|
| `Set.of(a, b, c)` | Unmodifiable | Throws `IllegalArgumentException` | Create a fixed set of values directly from arguments |
| `new HashSet<>(collection)` | Mutable | Automatically removes duplicates | Create an updatable set from existing data |
| `Set.copyOf(collection)` | Unmodifiable | Keeps only one element among duplicates | Create an unmodifiable Set copy from a Collection |

Points to remember when choosing an API:

- Use `Set.of` when the argument list is known and must contain no duplicates or `null`.
- Use `new HashSet<>(collection)` when you need a mutable Set and want to deduplicate elements.
- Use `Set.copyOf(collection)` when you already have a Collection and want to create an unmodifiable Set. This API does not share the same duplicate policy as `Set.of`: duplicate elements in the source Collection are merged.
- Both `Set.of` and `Set.copyOf` disallow `null` elements.

## 8. Value-Based Characteristics

Sets created by static factories like `Set.of` are value-based. Use them based on content value rather than relying on object identity.

Do not:

- Compare two factory results using `==` to conclude they have the same contents.
- Use `System.identityHashCode` as a content identifier.
- Use the Set instance itself as a monitor for synchronization with `synchronized`.

Use `equals` to compare contents and Set APIs to check membership. The factory may reuse an appropriate instance or create a different instance; code should not depend on that choice.

## 9. Common Mistakes

**Calling add or remove to update Set.of**

Mutating operations throw `UnsupportedOperationException`. Create a new `HashSet` if you need to modify the set.

**Passing data with duplicate elements**

`Set.of` throws `IllegalArgumentException`; it does not deduplicate automatically. If you want deduplication, create a `HashSet` from a Collection.

**Passing null**

`Set.of` throws `NullPointerException`. Validate input or choose another structure if `null` carries business meaning.

**Assuming order matches argument order**

Set does not guarantee iteration order. If order is required, choose `List` or a Set with an appropriate ordering contract.

**Assuming unmodifiable means deep immutable**

The Set does not allow adding or removing elements, but mutable objects inside can still change state. Consider element immutability as well if stable data is required.

## 10. Usage Checklist

Before using `Set.of`, verify:

- The set is created from a known number of values at call time.
- There are no `null` elements.
- No two elements are equal according to `equals`.
- The application does not need to add or remove elements after creation.
- The application does not depend on iteration order.
- The code does not rely on the identity of the Set instance.

`Set.of` is a modern, concise, and expressive factory for creating unmodifiable Sets. Use it for fixed data, while choosing `HashSet`, `LinkedHashSet`, or `List` when mutability or ordering requirements differ.
