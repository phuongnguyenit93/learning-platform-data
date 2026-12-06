# Multiple Type Parameters and Parameter Relationships

> **Chapter:** Generic Types — **Module:** `JAVA_VERSION_JAVA5`. Java 5 introduced *generics* to the language; since then, a type or method can declare multiple type parameters and describe relationships between input data, output data, keys, values, or elements within a structure. This lesson focuses only on mechanisms still useful in modern Java. Examples using APIs/syntax introduced after Java 5 will be explicitly noted.

## 1. Learning objectives

After this lesson, you will be able to:

1. Declare classes, interfaces, and methods with two or more type parameters, such as `Pair<A, B>`, `Map<K, V>`, and `BiFunction<T, U, R>`.
2. Distinguish **independent type parameters** from **related type parameters** through repeated type names, `extends` bounds, and wildcards.
3. Specify which type is preserved, which type is transformed, and which type must be a subtype of another in an API signature.
4. Use type inference, bounded type parameters, and the PECS rule to design flexible yet type-safe generic methods.
5. Recognize limitations caused by *type erasure*, the *invariance* of generics, and common API design mistakes.

## 2. Overview: what are multiple type parameters used for?

A type parameter is a **type variable** declared inside `<...>`. The `List<E>` class has one type parameter; `Map<K, V>` has two; `BiFunction<T, U, R>` has three. Each parameter represents **a role** in the API contract.

| Example | Meaning of parameters | Relationship expressed |
|---|---|---|
| `Pair<A, B>` | `A` is the first element's type, `B` is the second element's type | Two positions can hold two different types |
| `Map<K, V>` | `K` is the key type, `V` is the value type | Each entry pairs a key of type `K` with a value of type `V` |
| `Map.Entry<K, V>` | Key and value of **the same entry** | `getKey()` returns `K`; `getValue()` returns `V` |
| `Function<T, R>` | `T` is the input, `R` is the result | A call `apply(T)` produces `R` |
| `BiFunction<T, U, R>` | Two input types `T`, `U` and one result type `R` | `apply(T, U)` returns `R` |
| `Repository<ID, ENTITY>` (application-defined) | Identifier type and entity type | `findById(ID)` returns an entity of the same `ENTITY` type |

`Map` and `Map.Entry` existed before Java 5 but were **retrofitted with generics** in Java 5. `Function`/`BiFunction` are Java 8 interfaces; they clearly illustrate how generic contracts from Java 5 continue to be used today.

What to distinguish:

- **Independent:** `Pair<String, Integer>` has two different types; `A` and `B` do not need to have an inheritance relationship.
- **Unified across positions:** if a method uses the same type variable `T` in multiple positions, the compiler finds a type `T` that satisfies all constraints.
- **Bounded:** `<T extends Number>` only accepts types satisfying the upper bound `Number`.
- **Relationship between two type variables:** `<Parent, Child extends Parent>` explicitly states that `Child` must be compatible as a subtype of `Parent`.
- **Direction of data flow:** `? extends T` describes a source producing values readable as `T`; `? super T` describes a destination able to receive values of type `T`.

Names like `K`/`V` or `A`/`B` are only conventions and have no special meaning to the JVM. **Their positions of appearance and their bounds** are what create the type contract.

## 3. Declaring a class with two type parameters

### 3.1. `Pair<A, B>`: two components with independent types

Example of a class holding a job ID and retry count:

~~~java
public final class Pair<A, B> {
    private final A first;
    private final B second;

    private Pair(A first, B second) {
        this.first = first;
        this.second = second;
    }

    public static <X, Y> Pair<X, Y> of(X first, Y second) {
        return new Pair<>(first, second);
    }

    public A first() {
        return first;
    }

    public B second() {
        return second;
    }
}
~~~

Using the class:

~~~java
Pair<String, Integer> attempt = Pair.of("JOB-17", 3);

String jobId = attempt.first();
int retries = attempt.second(); // Unboxing Integer -> int.

Pair<Long, String> user = Pair.of(101L, "Minh");
Long id = user.first();
String name = user.second();

// Pair<String, Integer> invalid = Pair.of(123, "JOB-17");
// Lỗi biên dịch: kiểu của hai thành phần không đúng hợp đồng khai báo.
~~~

Notable points:

- `Pair<A, B>` has **two class-level type parameters**. Inside the class, `A` and `B` appear in field types, constructor parameters, and return types.
- `Pair<String, Integer>` and `Pair<Long, String>` use **the same class definition** with different concrete types.
- `static <X, Y> Pair<X, Y> of(...)` has **the static method's own type parameters**. A static method cannot directly reference `A`/`B` of individual instances; therefore, it declares `<X, Y>` itself.
- `new Pair<>(...)` uses the diamond operator (Java 7+). With Java 5, types must be specified explicitly on the constructor call: `new Pair<X, Y>(first, second)`.
- Two `final` fields ensure the references inside `Pair` cannot be reassigned after creation; however, if the object a field points to is mutable, that object itself can still change. That is **shallow immutability**, not deep immutability.

In modern Java, a simple data structure can also be expressed with `record Pair<A, B>(A first, B second) {}` (records were standardized in Java 16). Generics and the `A`/`B` relationship remain the same; `record` only shortens the data declaration.

### 3.2. When to choose two parameters instead of one?

If two values **can have different types**, use `<A, B>`. If all positions **must operate under the same parameterized type**, use one type variable `<T>` repeated at those positions.

~~~java
// Hai vai trò độc lập:
Pair<String, Integer> productQuantity = Pair.of("SSD", 2);

// Hai giá trị đều được nhìn dưới cùng một kiểu trong API:
Pair<String, String> endpoints = Pair.of("api-a", "api-b");
~~~

Repeating a variable `T` across multiple parameters **does not guarantee that two arguments have the exact same runtime class**. The compiler can choose a common supertype. For example, `String` and `Integer` are both assignable to `Object`, so a `<T>` method taking two `T`s can still accept them when `T` is inferred as `Object`. What is guaranteed is **type compatibility under the compile-time contract**, not runtime class identity.

## 4. Relationships created by using the same type name

Suppose we want to append elements to a destination list:

~~~java
import java.util.ArrayList;
import java.util.List;

public class AppendExample {
    static <T> void append(List<T> destination, List<? extends T> source) {
        destination.addAll(source);
    }

    public static void main(String[] args) {
        List<Number> numbers = new ArrayList<>();
        List<Integer> integers = List.of(1, 2, 3);

        append(numbers, integers);
        System.out.println(numbers); // [1, 2, 3]
    }
}
~~~

`T` appears in **two parameters**: the destination holds `T`, and the source holds elements of a subtype of `T`. In the call above, `T` can be `Number`. No cast is needed; the compiler proves that each element of `List<Integer>` can be added to `List<Number>`.

`List.of` was introduced in Java 9; replace it with `Arrays.asList(1, 2, 3)` if you need to run the example on an older Java environment. The generic parts `<T>` and `? extends T` have existed since Java 5.

**Why not just use `List<?>` on both sides?**

~~~java
// Ý tưởng không an toàn:
// static void appendUnknown(List<?> target, List<?> source) {
//     target.add(source.get(0)); // Không biên dịch.
// }
~~~

Each `?` symbol can represent **a different unknown type**. The compiler has no proof that an element taken from `source` is safe to insert into `target`. A **named** type variable like `T` helps express and bind the positions together.

**Principle:** if you need to express a relationship between input and output, or among multiple parameters, you usually need a named type variable (`T`, `K`, `V`, ...) instead of using independent wildcards everywhere.

## 5. Methods with multiple type parameters: `<A, B, R>`

A generic method can declare type parameters **independent of its enclosing class's type**. Consider the problem of combining two lists element by element to produce a new result.

### 5.1. `zipWith` example: two sources, one result

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiFunction;

public class ZipWithExample {
    static <A, B, R> List<R> zipWith(
            List<? extends A> left,
            List<? extends B> right,
            BiFunction<? super A, ? super B, ? extends R> combine) {

        if (left.size() != right.size()) {
            throw new IllegalArgumentException("Hai danh sách phải cùng kích thước");
        }

        List<R> result = new ArrayList<>();
        for (int i = 0; i < left.size(); i++) {
            R item = combine.apply(left.get(i), right.get(i));
            result.add(item);
        }
        return result;
    }

    public static void main(String[] args) {
        List<String> names = List.of("Bút", "Vở", "Sách");
        List<Integer> quantities = List.of(4, 2, 1);

        List<String> summaries = zipWith(
                names,
                quantities,
                (name, quantity) -> name + ": " + quantity
        );

        System.out.println(summaries);
        // [Bút: 4, Vở: 2, Sách: 1]
    }
}
~~~

In this call, we can understand `A = String`, `B = Integer`, and `R = String`:

| Position | Type relationship |
|---|---|
| `List<? extends A> left` | Supplies elements readable as type `A` |
| `List<? extends B> right` | Supplies elements readable as type `B` |
| `BiFunction<? super A, ? super B, ? extends R>` | Accepts data of types `A`/`B` and produces a result readable as `R` |
| `List<R>` | Result is always a list of elements of type `R` |

Why are **three** type parameters needed? The two inputs can have different types and the output can be a third type. If a single `T` were used for all of them, the API would lose the ability to express this difference or would require unnecessary casts.

`BiFunction` and lambdas were introduced in Java 8, and `List.of` in Java 9; they still use the generic declaration syntax available since Java 5. The function above intentionally throws an error when the two lists differ in size to avoid silently losing data. Another API might choose a policy of zipping up to the shorter length, but should state it clearly in the contract.

### 5.2. Where are types defined?

~~~java
class Holder<T> {
    private final T value;

    Holder(T value) {
        this.value = value;
    }

    // R là biến kiểu của phương thức, có thể khác T của lớp.
    <R> R convert(java.util.function.Function<? super T, ? extends R> mapper) {
        return mapper.apply(value);
    }

    // U là biến kiểu riêng của phương thức static.
    static <U> Holder<U> of(U value) {
        return new Holder<>(value);
    }
}
~~~

- `T` exists in **the scope of `class Holder<T>`**.
- `R` exists in **the scope of the `convert` method**, expressing the converted result type.
- `U` exists in **the scope of the static `of` method**. A static method cannot use the instance's `T` without declaring its own type variable.
- Different type variable names can be written according to role, such as `ID`, `ENTITY`, `IN`, `OUT`; they are still valid Java type variables.

Avoid writing a `<T>` method inside `class Holder<T>` just to reuse the letter `T`: within the method scope, the new `T` can **shadow** the class's `T` and cause confusion. Choose another name when the role is different.

## 6. Interaction between the two parameters of `Map<K, V>`

`Map<K, V>` is the most practical example of a two-type-parameter API. When used:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();
stock.put("keyboard", 12);
stock.put("monitor", 3);

Integer keyboardCount = stock.get("keyboard");
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    String sku = entry.getKey();
    Integer count = entry.getValue();
    System.out.println(sku + " = " + count);
}
~~~

The method signatures and internal structure already link the roles of `K` and `V`:

- `put(K key, V value)` accepts a key and value of the declared types.
- `get(Object key)` returns `V` (or `null`), because the `Map.get` signature intentionally takes `Object` instead of `K`. **Do not infer** that Java always forces the lookup argument of `get` to have type `K` at compile time.
- `entrySet()` lets you iterate over `Set<Map.Entry<K, V>>`, where `getKey()` has type `K` and `getValue()` has type `V`.
- `Map<K, V>` does not automatically ensure every value `V` is unique or that keys and values have a specific business relationship; it primarily describes **the type of each role**.

### 6.1. Transforming the result structure: `Map<K, V>` to `Map<V, List<K>>`

If multiple keys point to the same value, inverting a map into `Map<V, K>` can lose keys. The following method groups all keys by value:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class GroupKeysExample {
    static <K, V> Map<V, List<K>> groupKeysByValue(Map<K, V> source) {
        Map<V, List<K>> result = new HashMap<>();

        for (Map.Entry<K, V> entry : source.entrySet()) {
            result.computeIfAbsent(
                    entry.getValue(),
                    ignored -> new ArrayList<>()
            ).add(entry.getKey());
        }
        return result;
    }

    public static void main(String[] args) {
        Map<String, Integer> source = Map.of(
                "job-A", 200,
                "job-B", 200,
                "job-C", 404
        );

        Map<Integer, List<String>> grouped = groupKeysByValue(source);
        System.out.println(grouped.get(200)); // [job-A, job-B] hoặc [job-B, job-A]
    }
}
~~~

This is **a concrete type relationship**: the input has keys `K` and values `V`; the output uses `V` as the key, and the value is **a list of `K`**. No casts are needed. The order of elements in each list depends on the iteration order of the source map; `Map.of` does not guarantee iteration order.

`computeIfAbsent` was added to `Map` in Java 8 and `Map.of` in Java 9. The problem and generic signature still apply to modern Java, even though an implementation in Java 5 would need manual `get`/`put`.

**Note on keys:** types used as map keys must have an appropriate `equals`/`hashCode` contract and avoid state mutations that affect them while inside the map. The `K`/`V` relationship does not replace these rules.

## 7. Subtype relationship between parameters: `<Parent, Child extends Parent>`

Two type variables do not have to be independent. You can require the second type variable to have an inheritance relationship with the first:

~~~java
import java.util.ArrayList;
import java.util.List;

class MergeExample {
    static <Parent, Child extends Parent> List<Parent> merge(
            Parent first,
            List<Child> additions) {
        List<Parent> result = new ArrayList<>();
        result.add(first);
        result.addAll(additions);
        return result;
    }

    static void demo() {
        List<Number> numbers = merge(
                3.5, // Double, có thể được nhìn như Number.
                List.of(1, 2, 3) // List<Integer>.
        );
        System.out.println(numbers);
    }
}
~~~

The `Child extends Parent` part expresses that **Child must be a subtype of Parent** (or Parent itself). The type parameters are declared in order so that `Child` can use `Parent` in its bound. In the example, `Parent = Number` and `Child = Integer` can be inferred.

However, if `Child` appears **only once** in the signature, it can be written more concisely:

~~~java
static <Parent> List<Parent> merge(
        Parent first,
        List<? extends Parent> additions) {
    List<Parent> result = new java.util.ArrayList<>();
    result.add(first);
    result.addAll(additions);
    return result;
}
~~~

**Design rule:** only name a new type parameter when you need to **refer to it again** or express a relationship that cannot be stated clearly with a wildcard. In public APIs, adding type variables without adding meaning makes the signature unnecessarily complex.

## 8. Type bounds: a parameter constrained by another contract

### 8.1. Upper bound with `extends`

Suppose we need to return keys in natural order from a map:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

class KeySorter {
    static <K extends Comparable<? super K>, V>
    List<K> sortedKeys(Map<K, V> values) {
        List<K> keys = new ArrayList<>(values.keySet());
        Collections.sort(keys);
        return keys;
    }
}
~~~

Here:

- `K` is both **the key type of the map** and **the element type of the resulting list**.
- `K extends Comparable<? super K>` ensures that keys can be compared with keys of the same type under the appropriate contract; `? super K` is used to also support a type `K` that implements `Comparable` for a supertype.
- `V` is independent: there is no comparability requirement on it, because the algorithm only sorts **keys**.

Replacing `<K extends Comparable<? super K>, V>` with `<K, V>` and calling `Collections.sort(keys)` will not compile: the compiler has no proof that every `K` can be compared according to natural order.

**Caution:** if the map contains `null` keys or objects whose `compareTo` does not obey the comparison contract, sorting can still fail. Type bounds provide a type-level contract, not automatic validation of all runtime data.

### 8.2. Multiple bounds (*intersection bound*)

Java allows a type variable to have multiple bounds using the `&` symbol:

~~~java
static <T extends Number & Comparable<T>> T maxNumber(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}

Integer bigger = maxNumber(5, 9);      // 9
Double greater = maxNumber(2.5, 1.5); // 2.5
~~~

In `<T extends Number & Comparable<T>>`, `T` must satisfy **both** contracts: be a `Number` and implement `Comparable<T>`. If there is a class bound, the class must come **first**; subsequent bounds are interfaces. You cannot put multiple unrelated classes into an intersection bound to simulate multiple inheritance.

Each bound should appear only when the method needs to use that capability. Do not add bounds just to be "stricter" if it excludes valid types that the algorithm can still handle.

### 8.3. Self-referential bound: `<E extends Enum<E>>`

This is a special relationship pattern, built into modern APIs:

~~~java
import java.util.EnumSet;

enum Access { READ, WRITE, ADMIN }

class EnumHelpers {
    static <E extends Enum<E>> EnumSet<E> one(E value) {
        return EnumSet.of(value);
    }

    static void demo() {
        EnumSet<Access> permissions = one(Access.READ);
        System.out.println(permissions.contains(Access.READ)); // true
    }
}
~~~

`E extends Enum<E>` constrains `E` to be an enum type. Both `EnumSet` and this bound pattern remain very useful for building libraries that work with **any enum** without losing the concrete type. This is an example of **F-bounded polymorphism**: the type variable appears inside its own bound. There is no need to reinvent `Enum`; use the standard APIs.

## 9. Wildcards when multiple parameters cross API layers

### 9.1. Why is `Map<String, Integer>` not a `Map<Object, Number>`?

Java generics are **invariant**: even though `String` is a subtype of `Object` and `Integer` is a subtype of `Number`, a `Map<String, Integer>` is **not** a subtype of `Map<Object, Number>`. If direct assignment were allowed, code could insert a key or value of the wrong type into the original map.

~~~java
Map<String, Integer> source = new java.util.HashMap<>();
// Map<Object, Number> wrong = source; // Lỗi biên dịch.

Map<? extends Object, ? extends Number> readable = source;
// readable.put("another", 10); // Không an toàn để ghi: kiểu cụ thể chưa biết.
~~~

Wildcards provide **a wider-typed view** while preserving type safety. Each `?` has an independent meaning unless linked via a named type variable in the signature.

### 9.2. Copying entries between two maps with compatible types

~~~java
import java.util.HashMap;
import java.util.Map;

public class CopyMapExample {
    static <K, V> void copyEntries(
            Map<? extends K, ? extends V> source,
            Map<? super K, ? super V> destination) {

        for (Map.Entry<? extends K, ? extends V> entry : source.entrySet()) {
            destination.put(entry.getKey(), entry.getValue());
        }
    }

    public static void main(String[] args) {
        Map<String, Integer> input = Map.of("A", 10, "B", 20);
        Map<Object, Number> output = new HashMap<>();
        copyEntries(input, output);
        System.out.println(output);
    }
}
~~~

Read this signature according to **PECS — Producer Extends, Consumer Super**:

| Role | Type | Guaranteed safe operations |
|---|---|---|
| `source` — producer | `Map<? extends K, ? extends V>` | Get keys as `K`, get values as `V` |
| `destination` — consumer | `Map<? super K, ? super V>` | Put keys of type `K` and values of type `V` |
| Each entry | `Map.Entry<? extends K, ? extends V>` | Read key/value from source without casting |

Here `K` and `V` **are reused across both parameters**: the compiler must find types `K`/`V` bridging the source data and destination structure. If the destination is `Map<Number, String>` and the source is `Map<String, Integer>`, the constraints will not be satisfied because a string key cannot be added as a `Number`.

On a concrete map, `Map.putAll` already provides a very useful copy mechanism with wildcards. The custom example above helps analyze type relationships and is not intended to replace the standard API when `putAll` already fits.

**Limitation:** the copy method does not perform synchronization itself. If multiple threads access the same map, consider `ConcurrentHashMap`, locks, or data ownership models according to business requirements.

## 10. Designing multi-parameter APIs for applications

A practical model is a repository accepting an identifier of type `ID` and managing entities of type `ENTITY`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

interface Repository<ID, ENTITY> {
    void save(ID id, ENTITY entity);
    Optional<ENTITY> findById(ID id);
}

final class InMemoryRepository<ID, ENTITY>
        implements Repository<ID, ENTITY> {

    private final Map<ID, ENTITY> data = new HashMap<>();

    @Override
    public void save(ID id, ENTITY entity) {
        data.put(
                Objects.requireNonNull(id, "id"),
                Objects.requireNonNull(entity, "entity")
        );
    }

    @Override
    public Optional<ENTITY> findById(ID id) {
        return Optional.ofNullable(data.get(id));
    }
}

public class RepositoryExample {
    public static void main(String[] args) {
        Repository<Long, String> users = new InMemoryRepository<>();
        users.save(1001L, "An");

        String name = users.findById(1001L).orElse("Không tìm thấy");
        System.out.println(name); // An

        // users.save("1001", "An"); // Lỗi biên dịch: ID phải là Long.
        // Integer age = users.findById(1001L).orElse(0);
        // Lỗi biên dịch: kết quả là String, không phải Integer.
    }
}
~~~

The relationships expressed by generic types:

1. `Repository<ID, ENTITY>` separates **key type** and **entity type**.
2. `save(ID, ENTITY)` constrains both roles when saving.
3. `findById(ID)` takes **the same ID type** and returns `Optional<ENTITY>` with **the same ENTITY type** declared.
4. `InMemoryRepository<ID, ENTITY> implements Repository<ID, ENTITY>` preserves the contract across the implementing class; types are not lost going from interface to implementation.
5. When declaring `Repository<Long, String>`, all methods are viewed under the concrete types `Long` and `String`.

`Optional` appeared in Java 8 and is still widely used to represent potentially absent results. `Objects.requireNonNull` appeared in Java 7. `HashMap` in the example **is not thread-safe**; a concurrently called repository must choose an appropriate data structure and synchronization approach. Do not infer concurrency safety merely from the presence of generics.

**Contract limitation:** `Repository<Long, String>` only guarantees the *types* of the identifier and entity. It does not automatically enforce business rules such as "the ID value must equal the id field inside ENTITY", does not validate data, and does not create transactions.

## 11. Type inference with multiple parameters

The Java compiler usually determines types from arguments, the expected type at the assignment site, and constraints:

~~~java
Pair<String, Integer> a = Pair.of("timeout", 30);
Pair<Long, String> b = Pair.of(200L, "OK");

// Chỉ rõ kiểu khi cần hoặc khi muốn làm ý định thật tường minh:
Pair<String, Integer> c = Pair.<String, Integer>of("retries", 3);

// Kiểu suy luận được ràng buộc bởi biến nhận:
Pair<Object, Object> d = Pair.of("x", 42);

// Không thể đưa Integer vào vị trí B khi B phải là String:
// Pair<String, String> invalid = Pair.of("x", 42);
~~~

In modern APIs, syntax like `var item = Pair.of("x", 42);` (Java 10+) can also be inferred by the compiler, though **the inferred type** depends on the right-hand expression. Use explicit declared types when they help readers understand the contract or when you need to control inference bounds.

### 11.1. The same type variable does not mean two identical runtime classes

~~~java
import java.util.List;

class TypeInferenceExample {
    static <T> List<T> together(T left, T right) {
        return List.of(left, right);
    }

    static void demo() {
        List<String> strings = together("A", "B");
        List<Object> mixed = together("A", 10);
        System.out.println(strings);
        System.out.println(mixed);
    }
}
~~~

`List<Object> mixed` is valid: `T` can be inferred as `Object` from context. Therefore, if the requirement is that **two arguments must have the exact same runtime class**, declaring `<T>` alone is not enough; separate data/runtime checks are needed if the problem genuinely requires that condition.

### 11.2. When type inference becomes confusing

A signature with multiple type parameters and nested wildcards can produce long error messages. How to analyze it:

1. Identify **each role** (`A`: first source, `B`: second source, `R`: result).
2. Write down the **actual types** at the call site and the **expected type** at the assignment site.
3. Read bounds as conditions: `X extends T` must satisfy the upper bound; `? super T` must be able to receive `T`.
4. If needed, add explicit local types or specify a type witness such as `Pair.<String, Integer>of(...)`.
5. If an API requires too many type variables just to be called, revisit the data model and contract; sometimes an explicit domain type is easier to use.

Do not use raw types or unchecked casts just to "dodge" inference errors: doing so turns a compile-time error into a latent runtime error.

## 12. Type erasure and limitations in modern Java

Java generics rely primarily on **type erasure**. The compiler checks constraints at compile time, and bytecode does not create a separate runtime class for each combination of type parameters. Therefore:

~~~java
Pair<String, Integer> first = Pair.of("a", 1);
Pair<Long, Double> second = Pair.of(2L, 3.5);

System.out.println(first.getClass() == second.getClass()); // true
~~~

Some important consequences:

| Situation | Valid? | Reason |
|---|---|---|
| `new Pair<String, Integer>(...)` when constructor permits | Yes | Types are checked at compile time |
| `value instanceof Pair<?, ?>` | Yes | Runtime class check with unbounded wildcards |
| `value instanceof Pair<String, Integer>` | No | Cannot check concrete type arguments as a separate runtime class |
| `new Pair<String, Integer>[5]` | No | Cannot directly create an array of a non-reifiable parameterized type |
| `Pair<int, Integer>` | No | Generic parameters require reference types; primitives such as `int` are invalid |
| Overloading `f(Pair<String, Integer>)` and `f(Pair<Long, Double>)` | No | After erasure, both parameter signatures have the same `Pair` form |

Example of a raw type to avoid:

~~~java
// Raw type làm mất một phần kiểm tra kiểu và có thể tạo cảnh báo unchecked:
// Pair raw = Pair.of("x", 2);
// Pair<String, Integer> typed = raw;
~~~

Generic metadata is still stored in some class/method signatures and can be read via reflection; *erasure* does not mean every trace of generics is removed from all metadata. Still, you cannot distinguish two objects `Pair<String, Integer>` and `Pair<Long, Double>` solely by `getClass()`.

## 13. Common mistakes when designing relationships between types

### 13.1. Using `Object` when the relationship can actually be expressed

~~~java
// Quá rộng: caller phải ép kiểu và có thể sai runtime.
// static Object convert(Object input) { ... }

// Giữ rõ kiểu đầu vào và kết quả:
static <IN, OUT> OUT convert(
        IN input,
        java.util.function.Function<? super IN, ? extends OUT> mapper) {
    return mapper.apply(input);
}
~~~

In modern Java, in many cases it suffices to call `mapper.apply(input)` directly. The purpose of the example is to show `IN` and `OUT` preserving their relationship in the contract, not to encourage pointless wrappers.

### 13.2. Using too many type parameters

If a type parameter appears only once and has no special bound, a wildcard can be used. For example, `<T, U extends T> void add(List<T> list, U item)` can usually be simplified to `<T> void add(List<T> list, T item)`. Every new type variable should have a reason: **linking positions together** or **stating a bound**.

### 13.3. Misunderstanding wildcard read/write directions

`List<? extends T>` generally allows reading as `T` but does not allow inserting arbitrary `T` elements. `List<? super T>` allows adding elements of type `T` but reading can only guarantee a broad type such as `Object`. If a method **both reads and writes** the same list with a known element type, `List<T>` is usually used.

### 13.4. Confusing type safety with runtime contracts

- `Map<K, V>` does not perform business validation, does not guarantee key uniqueness by logic outside `equals` rules, and does not guarantee order if the implementation does not promise it.
- `Pair<A, B>` does not automatically generate `equals`/`hashCode` based on the two components when you write a normal class. If value-based comparison is needed, define them or use a `record` when appropriate.
- `Repository<ID, ENTITY>` does not automatically provide durable storage, transactions, or thread safety.
- `Future<V>` (part of `java.util.concurrent` since Java 5) expresses **the task's result type**; it does not guarantee task success, does not prevent business errors, and may require handling cancellation/interruption/timeouts.
- `AtomicReference<T>` controls atomic updates on **the reference**, and does not automatically make any mutable object inside thread-safe.

### 13.5. Designing type names that do not convey roles

In general generic structures, `T`, `U`, `R` or `K`, `V` are familiar names. In business domain code, `ID`, `ENTITY`, `REQUEST`, `RESPONSE` may be clearer:

~~~java
interface Handler<REQUEST, RESPONSE> {
    RESPONSE handle(REQUEST request);
}
~~~

Here a `handle` method directly links the interface's two type parameters. Meaningful names help readers check the contract without opening the implementation.

## 14. Summary of design choices

| Purpose | Signature pattern | When to use |
|---|---|---|
| Store two components that may have different types | `Pair<A, B>` | Small data, two clear roles; consider a domain type if meaning is important |
| Pair identifier with entity | `Repository<ID, ENTITY>` | Data contract that needs to be preserved across multiple layers |
| Accept multiple values of the same related type | `<T> ... (T x, T y)` | Caller and compiler can determine a common type `T` |
| One source, one result of a different type | `<IN, OUT> OUT ... (IN value, ...)` | Typed data transformation |
| Two sources, one result | `<A, B, R> R ... (A a, B b, ...)` | Combining two differently typed sources |
| Require subtype between variables | `<Parent, Child extends Parent>` | Need to explicitly preserve `Child` in multiple positions |
| Only need to read subtype elements | `? extends T` | Source parameter, reading via type `T` |
| Only need to receive elements of type T | `? super T` | Destination parameter, safely adding `T` |
| Need comparability | `<T extends Comparable<? super T>>` | Sorting or selecting by natural order |
| API working with any enum | `<E extends Enum<E>>` | `EnumSet`, `EnumMap`, and enum-handling utilities |

**Core principle:** choose the number of type parameters according to the number of **truly independent type roles**. Then reuse type names, `extends`, or wildcards where positions need to be linked. A good generic signature lets the compiler prove what API users need to rely on.

## 15. Practice exercises

### Exercise 1 — Build a data structure with two roles

Write `Pair<A, B>` containing two `final` fields, two getters, and a static factory `of`. Create:

- `Pair<String, Integer>` for product code and quantity.
- `Pair<Long, Boolean>` for identifier and active status.
- A call that intentionally swaps the type positions to observe the compiler error.

**Self-explain:** why must the factory declare `static <X, Y>` instead of directly using the class's `A`/`B`?

### Exercise 2 — Use three type parameters

Write `<A, B, R> List<R> zipWith(...)` taking two equal-sized lists and a `BiFunction`. Try:

- `List<String>` + `List<Integer>` → `List<String>`, formatted as `"name x quantity"`.
- `List<Integer>` + `List<Integer>` → `List<Long>`, multiplying the two numbers position by position and converting to `long`.
- Two lists of different sizes → throw `IllegalArgumentException` with a clear message.

**Self-explain:** why does the result type need a separate `R`, rather than forcing it to be `A` or `B`?

### Exercise 3 — Producer/consumer relationship

Write `<K, V> void copyEntries(Map<? extends K, ? extends V> src, Map<? super K, ? super V> dst)`. Try copying:

- `Map<String, Integer>` → `Map<Object, Number>`: valid.
- `Map<String, Integer>` → `Map<Number, Object>`: invalid.

**Self-explain:** how do each `? extends` and `? super` protect read/write operations?

### Exercise 4 — Bounded type parameter

Write a `sortedKeys(Map<K, V>)` function that only allows keys with natural ordering. Test `Map<String, Integer>` and explain why `K extends Comparable<? super K>` cannot be omitted while still using `Collections.sort` safely.

### Exercise 5 — Domain-oriented design

Create `Handler<REQUEST, RESPONSE>` with the method `RESPONSE handle(REQUEST request)`. Write an implementation converting `String` to `Integer`, handling invalid input with an appropriate exception. Then think: in what cases should you use Java 8's built-in `Function<String, Integer>` instead of creating a new interface?

## 16. Self-check questions

1. In `Map<K, V>`, do `K` and `V` have to be two different classes?
2. Why is `Pair<String, Integer>` not automatically a subtype of `Pair<Object, Number>`?
3. Does using the same type variable `T` in two positions mean the two arguments always have the same runtime class?
4. What is the difference between `<T>`, `<? extends T>`, and `<? super T>`?
5. In `<K extends Comparable<? super K>, V>`, which parameter does the bound constrain and for what purpose?
6. Why is `Map<V, List<K>>` a safer result than `Map<V, K>` when grouping keys that share the same value?
7. Why do static methods in `Pair<A, B>` need to declare their own type parameters?
8. Why is `instanceof Pair<String, Integer>` invalid in Java?

## 17. Key takeaways

From Java 5 to modern Java, generics make data types a checkable part of the program contract:

- **Multiple type parameters** describe independent roles, such as `K`/`V`, `A`/`B`, or `REQUEST`/`RESPONSE`.
- **The same type variable in multiple positions** gives the compiler a basis to constrain data exchanged between parameters and results.
- **Bounds and wildcards** express subtype relationships, read/write directions, and the minimum capabilities an algorithm requires.
- **Type inference** reduces repetitive syntax, but does not replace designing clear signatures.
- **Type erasure** limits the checks that can be performed at runtime; type safety is primarily checked at compile time.

When reading or writing a generic API, ask: **"What role does each type variable represent; in which positions does it appear; and what relationship between them does the compiler need to prove?"** This is how learning generics can be applied directly to collections, transformation APIs, repositories, and concurrent result types in modern Java.
