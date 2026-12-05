# Relationship Between Input Types and Return Types

In Java, a **generic method** can declare one or more **type parameters** to express the relationship between passed-in data and the return value. This is one of the most important values of generics from Java 5 to modern Java: the compiler checks type consistency right at the method call site, helping avoid manual casts and reducing errors discovered only at runtime.

For example, passing a `String` into an `identity` method can yield a result received as `String`; passing a `Map<String, Integer>` into a lookup method can yield a result of type `Integer`. This relationship comes from the **method signature**, not because the method automatically converts the object's type.

## 1. Reading type relationships in a method signature

A generic method declares its type parameters inside angle brackets `<...>` **before the return type**:

```java
public static <T> T identity(T value) {
    return value;
}
```

In the signature above:

- `<T>` **declares** the method's type parameter. `T` is a placeholder name representing a type determined at call time.
- `T value` says the argument `value` has a type corresponding to `T`.
- The `T` before the name `identity` says the result has the same type `T` determined for that call.
- The `static` keyword only indicates the method belongs to the class. **A generic method can be `static` or an instance method**; the generic aspect lies in the `<T>` declaration.

Example method calls (assuming `identity` is in class `GenericMethods`):

```java
String name = GenericMethods.identity("An");
Integer count = GenericMethods.identity(Integer.valueOf(12));

// Lỗi biên dịch: kết quả của identity(12) không phù hợp với String.
// String wrong = GenericMethods.identity(12);
```

The compiler **infers type arguments** (*type inference*) from call-site information. In the first call, `T` is resolved compatibly with `String`; in the second call, `T` matches `Integer`. A single method can serve many reference types while maintaining static type checking.

**Note:** `T` describes a **type** relationship, and does not guarantee the method always returns the exact same input object. Only the `return value;` body of `identity` itself guarantees the result is the exact reference passed in.

## 2. Common input–output relationship patterns

| Signature | Described relationship | When useful |
| --- | --- | --- |
| `<T> T identity(T value)` | Input type `T`, output type `T` | Preserving type across an operation |
| `<T> List<T> singleton(T value)` | One `T` becomes a collection containing `T` | Wrapping a value into a generic structure |
| `<T> T first(List<T> values)` | A list of `T` elements returns one `T` | Extracting an element without casting |
| `<K, V> V find(Map<K, V> map, K key)` | Key type `K` and value type `V` tied to the `Map`'s types | Retrieving typed data |
| `<I, O> O map(I input, Converter<I, O> converter)` | Input type `I`, output type `O` bridged by a converter | Transforming data between two types |

Names like `T` (*type*), `K` (*key*), `V` (*value*), `I` (*input*), and `O` (*output*) are only conventions. Other names can be chosen, but must be used consistently across related positions.

### 2.1. From a single value to a collection of the same type

```java
import java.util.Collections;
import java.util.List;

public final class CollectionHelpers {
    private CollectionHelpers() {
    }

    public static <T> List<T> singleton(T value) {
        return Collections.singletonList(value);
    }
}
```

```java
List<String> names = CollectionHelpers.singleton("An");
String firstName = names.get(0);

List<Integer> ids = CollectionHelpers.singleton(42);
Integer firstId = ids.get(0);
```

In `<T> List<T> singleton(T value)`, parameter `T` appears **inside** `List<T>` in the return type. This binds the list's element type to the type of `value`. `Collections.singletonList` creates a single-element list that does not allow adding or removing elements; that is a characteristic of the chosen API, not a general rule of generics.

### 2.2. From a collection of type `T` to a single element `T`

```java
import java.util.List;
import java.util.NoSuchElementException;

public final class ListHelpers {
    private ListHelpers() {
    }

    public static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new NoSuchElementException("Danh sach rong");
        }
        return values.get(0);
    }
}
```

```java
import java.util.Arrays;

String title = ListHelpers.first(Arrays.asList("Java", "Generics"));
Integer quantity = ListHelpers.first(Arrays.asList(10, 20, 30));
```

`List<String>` provides elements of type `String`, so the result of `first` can be received in a `String` variable. Similarly, `List<Integer>` returns `Integer`. Empty-list handling is **behavior specific to the method**, not inferred from `T`: here the method intentionally throws `NoSuchElementException` when there are no elements.

## 3. Multiple type parameters: inferring result type `V` from `Map<K, V>`

A method can use multiple type parameters to represent different roles:

```java
import java.util.Map;

public final class MapHelpers {
    private MapHelpers() {
    }

    public static <K, V> V find(Map<K, V> map, K key) {
        return map.get(key);
    }
}
```

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> inventory = new HashMap<String, Integer>();
inventory.put("BOOK-001", 25);

Integer available = MapHelpers.find(inventory, "BOOK-001");

Map<Long, String> users = new HashMap<Long, String>();
users.put(1001L, "An");

String displayName = MapHelpers.find(users, 1001L);
```

In the first call, `Map<String, Integer>` binds `K` to `String` and `V` to `Integer`; therefore the result is `Integer`. In the second call, `K` is `Long` and `V` is `String`. If a data type in the `Map` changes, the method signature still guarantees the result type matches the map's value type.

Note: `Map.get` has a parameter declared as `Object` in the Java library to support flexible lookup, whereas the `find` signature **intentionally requires `K key`** to express the key type relationship more explicitly in this API. The return value can still be `null` when the key is missing or mapped to `null`; generics do not automatically guarantee non-`null` values.

## 4. Different input and output types: a conversion rule is required

Input and output do not always have the same type. An **input `I` → output `O`** relationship can be expressed via a generic interface acting as a converter:

```java
public interface Converter<I, O> {
    O convert(I input);
}
```

Then write a method accepting both the input data and the corresponding converter:

```java
public final class ConversionHelpers {
    private ConversionHelpers() {
    }

    public static <I, O> O convert(I input, Converter<I, O> converter) {
        return converter.convert(input);
    }
}
```

Java 5 example, using an anonymous class to convert a string to its length:

```java
Converter<String, Integer> lengthConverter =
        new Converter<String, Integer>() {
            public Integer convert(String input) {
                return input.length();
            }
        };

Integer length = ConversionHelpers.convert("Generics", lengthConverter);
// length == 8
```

Here, `I` is `String` and `O` is `Integer`. **The two type parameters are independent in name**, yet `Converter<I, O>` supplies the rule and constraint allowing the compiler to link them together. Java does not automatically convert `String` to `Integer` just because a method has `<I, O>`. The conversion work must be performed by `Converter`'s `convert`.

With Java 8 and later, the standard interface `java.util.function.Function<T, R>` and lambda expressions let us write the same idea more concisely:

```java
import java.util.function.Function;

public static <I, O> O convertModern(
        I input, Function<? super I, ? extends O> converter) {
    return converter.apply(input);
}

Integer length = convertModern("Generics", text -> text.length());
```

This snippet uses **Java 8+ syntax** and does not compile on Java 5. `Function` and lambdas remain the common approach in modern Java; the idea regarding the relationship between input and output types stays the same.

## 5. Preserving exact return types with `extends` bounds

If a method needs to call a behavior not every type possesses, we add an **upper bound** to the type parameter. For example, finding the larger value using `Comparable`:

```java
public final class CompareHelpers {
    private CompareHelpers() {
    }

    public static <T extends Comparable<? super T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }
}
```

```java
String later = CompareHelpers.max("apple", "banana"); // "banana"
Integer bigger = CompareHelpers.max(10, 20);            // 20
```

The signature above simultaneously communicates two pieces of information:

1. Type `T` must support comparison via `Comparable<? super T>`, so the method body can call `compareTo` safely.
2. The result remains `T`, so callers receive `String`, `Integer`, or the appropriate concrete type used, rather than receiving only `Object` or `Comparable`.

The `? super T` part allows type `T` to implement `Comparable` for `T` itself **or a supertype of `T`**, making the constraint more flexible than `Comparable<T>` in appropriate type hierarchies.

A non-generic version like `Object max(Object a, Object b)` would lose type information in the result and prevent calling `compareTo` directly without checking/casting. Generic bounds clarify both the required capability and the output relationship in the API.

**Do not over-infer:** `<T> T pick(T a, T b)` does not force `a` and `b` to have the exact same **runtime class**. The compiler can infer a suitable common supertype for multiple arguments. `T` is a compile-time constraint, not a `getClass()` comparison.

## 6. When to use `T`, and when to use wildcard `?`

An important design principle is to **use a named type parameter when you need to express a relationship between multiple positions in the signature**. If you only need to accept data without retaining a specific element type in the output, a wildcard may be more appropriate.

Example with a list of numbers:

```java
import java.util.List;

public static Number firstAsNumber(List<? extends Number> values) {
    return values.get(0);
}

public static <T extends Number> T firstPreservingType(List<T> values) {
    return values.get(0);
}
```

```java
import java.util.Arrays;

Number n = firstAsNumber(Arrays.asList(10, 20));
Integer exact = firstPreservingType(Arrays.asList(10, 20));
```

In `firstAsNumber`, the API only promises to return `Number`; the specific `Integer` information is not expressed in the return type. In `firstPreservingType`, `T` appears in both `List<T>` and the return type, so this relationship is preserved.

Wildcards can also be combined with `T` to connect **data producers** and **data consumers**, for example a method adding all elements from a source list into a destination list:

```java
import java.util.List;

public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(1, 2, 3);
List<Number> output = new ArrayList<Number>();
appendAll(numbers, output); // output chứa 1, 2, 3
```

- `? extends T`: producer supplying elements readable as `T`.
- `? super T`: consumer destination accepting values of type `T` to be added.

This pattern is commonly remembered by the **PECS** rule (*Producer Extends, Consumer Super*). Even though `appendAll` returns `void`, it is still a useful generic method because it constrains the **type relationship between two input parameters**. That shows using generics is not limited to returning `T`.

## 7. Common traps when inferring return types

### 7.1. Declaring `<T>` does not mean types can be converted automatically

If a method takes `Object` yet claims to return `<T> T`, callers will have trouble knowing where any guarantee comes from that the data is actually `T`. Unchecked casts can lead to `ClassCastException` at runtime. When an API needs conversion, take a typed converter like `Converter<I, O>`; when needing a **runtime checked cast**, it can take `Class<T>`:

```java
public static <T> T checkedCast(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}

Object raw = "Java";
String text = checkedCast(raw, String.class);
```

`Class<T>.cast` checks the object's type at runtime and throws `ClassCastException` if incompatible (`null` values are allowed). The `Class<T>` argument is the runtime type information the method uses to check; type parameter `T` itself does not automatically provide a `Class<T>` object.

### 7.2. `null`, empty collections, and exceptions are not solved by generics

Return type `T` only guarantees the result is **type-compatible**; it does not guarantee a non-`null` value, presence of elements, or a successful transformation. A lookup method `<K, V> V find(...)` can return `null` when a key is missing. With Java 8+, `Optional<T>` is a tool that can express the absence of a result when designing new APIs, though a concrete data-handling contract must still be chosen.

### 7.3. `T` cannot be a primitive type

Type arguments must be reference types: use `Integer`, `Long`, `Double` instead of `int`, `long`, `double`. Java 5 supports *autoboxing/unboxing*, so `max(10, 20)` can infer the wrapper type `Integer`, without creating a generic `<int>` version.

### 7.4. Generic types do not form distinct runtime classes

Java implements generics via **type erasure**. Therefore, you cannot check `value instanceof T`, instantiate `new T()`, or use `T.class` in the method body. Generic types are checked primarily at compile time; if checking an object's class at runtime is necessary, pass `Class<T>` or use another suitable checking mechanism.

### 7.5. Do not assume every inference automatically picks the desired type

Type inference relies on constraints from arguments, parameter types, result usage sites, and Java version rules. In complex cases, you can **specify explicit type arguments** before the method name:

```java
String text = GenericMethods.<String>identity("Java");
List<String> empty = java.util.Collections.<String>emptyList();
```

Explicit type parameter syntax has existed since Java 5 and remains valid today. Java 8 improved type inference, especially with function call contexts and lambdas. Therefore, distinguish the **type relationship model** introduced in Java 5 from **syntactic inference capabilities** improved in later versions.

## 8. Complete Java 5 example: compile-time checking of type relationships

The following snippet can be placed in `GenericMethodRelations.java`. It illustrates three relationships: `T → T`, `(Map<K, V>, K) → V`, and `(I, Converter<I, O>) → O` without requiring syntax available only from Java 7 or Java 8.

```java
import java.util.HashMap;
import java.util.Map;

public class GenericMethodRelations {
    public interface Converter<I, O> {
        O convert(I input);
    }

    public static <T> T identity(T value) {
        return value;
    }

    public static <K, V> V find(Map<K, V> values, K key) {
        return values.get(key);
    }

    public static <I, O> O convert(I input, Converter<I, O> converter) {
        return converter.convert(input);
    }

    public static void main(String[] args) {
        String label = identity("Java 5");

        Map<String, Integer> inventory = new HashMap<String, Integer>();
        inventory.put("A01", 15);
        Integer quantity = find(inventory, "A01");

        Converter<String, Integer> countCharacters =
                new Converter<String, Integer>() {
                    public Integer convert(String input) {
                        return input.length();
                    }
                };
        Integer length = convert(label, countCharacters);

        System.out.println(label);    // Java 5
        System.out.println(quantity); // 15
        System.out.println(length);   // 6

        // Lỗi biên dịch nếu bỏ dấu //:
        // String invalid = identity(99);
        // Integer invalidLength = convert(10, countCharacters);
    }
}
```

The commented lines at the end illustrate the effect of type relationships: `identity(99)` does not return `String`, and `countCharacters` expects `String` rather than `Integer`. Both cases are caught by the compiler before running.

## 9. How to choose generic signatures when designing APIs

1. **Identify the relationship to preserve:** if input and output share the same type role, reuse `T`; if transforming into another type, declare separate roles `I`, `O` and provide a conversion rule.
2. **Place type parameters in related positions:** `<T> T first(List<T>)` says more than `<T> T first(List<?>)` because the first signature shows the origin of the return type.
3. **Add type bounds when the method needs specific behavior:** `<T extends Comparable<? super T>>` allows calling `compareTo` while keeping type `T` in the result.
4. **Prefer wildcards when an exact fixed type is not needed:** `List<? extends Number>` expresses a numeric element source; `List<? super T>` expresses a destination receiving `T`.
5. **Separate type checking from business handling:** generics check type compatibility at compile time; finding data, handling `null`, and choosing conversions must still be defined separately.

**Practice exercise:** Write a method `<T> T last(List<T> values)` returning the last element and throwing `NoSuchElementException` if the list is empty. Next, write `<K, V> V getOrDefault(Map<K, V> map, K key, V fallback)`; clearly define the contract when the key is present but its value is `null`. Finally, write `<I, O> List<O> transformAll(List<I> inputs, Converter<I, O> converter)` to transform an input list into an output list. For each method, explain **which position in the signature binds the output type to the input**, then try valid and invalid type calls to observe compiler errors.
