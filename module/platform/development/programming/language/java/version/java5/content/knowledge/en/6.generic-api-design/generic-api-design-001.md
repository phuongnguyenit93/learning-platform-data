# Modeling Type Relationships Instead of Call-Site Casting

> **Chapter:** Designing Generic APIs  
> **Scope:** Using generics introduced in Java 5 to express relationships between input types, output types, and collaborating objects directly in the API contract. These principles remain practical when using Collections, factories, repositories, and modern Java APIs.

## 1. The Problem: APIs Returning `Object` Shift Checking Responsibility to the Caller

Suppose an API retrieves data by identifier:

```java
interface Storage {
    Object find(String id);
}
```

Calling code must cast manually:

```java
User user = (User) storage.find("u-42");
```

This has three problems:

1. **The signature does not express a type contract.** Looking at `find(String)`, the compiler only knows the result is `Object`.
2. **The caller must guess the right type.** A non-`User` value could still be returned without the compiler preventing it.
3. **Errors tend to appear late.** If the actual data does not match, the cast can throw `ClassCastException` at runtime.

Code may contain no explicit cast yet still lack type safety if the API arbitrarily declares a type without any constraint from the input. The design goal is to **bring real type relationships into the signature**, so that the compiler can verify most assignments and calls.

One improvement is to put the object type into the storage contract:

```java
interface Repository<ID, E> {
    void save(ID id, E entity);
    E findById(ID id);
}
```

When a user declares `Repository<String, User>`, the compiler knows `findById(String)` returns `User`; no `(User)` cast is needed at the call site.

The two type parameters `ID` and `E` express two separate relationships:

- `ID` connects the key type in `save` with the lookup parameter in `findById`.
- `E` connects the entity type in `save` with the result of `findById`.

This linkage is the core value of generics in API design.

## 2. A Named Type Parameter Expresses a Relationship

Compare two signatures:

```java
Object first(List<?> values);
```

and

```java
<T> T first(List<T> values);
```

Both can read the first element of a list. However:

- The first signature says: "Accepts a list with an unknown element type; only guarantees the result is `Object`."
- The second signature says: "There is a shared type `T` between the list element and the return value."

With the second approach:

```java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(0);
}

String firstName = first(Arrays.asList("Lan", "Minh"));
Integer firstScore = first(Arrays.asList(90, 95));
```

The compiler infers `T = String` for the first call and `T = Integer` for the second call. The caller does not need to cast.

The `<T>` before the return type is the **method type parameter declaration**; `T` in `List<T>` and `T` in the return type are positions using **the same** declared parameter. Do not think of `T` as "freely substituted with any arbitrary type at each position".

### Three Questions to Identify Type Relationships

Before writing a signature, answer:

1. **Which types must be the same?** For example, the input list element and the return value are both `T`.
2. **Which types are independent?** For example, a conversion function has source type `S` and target type `R`; these two types do not have to be equal.
3. **Which types have constraints?** For example, comparison requires a type that supports `Comparable`, rather than operating arbitrarily on an `Object`.

If there is no relationship to express, a wildcard like `Collection<?>` may be simpler and clearer than declaring an extra `<T>`.

## 3. Placing Type Parameters in the Right Place: Class, Interface, or Method?

### 3.1. Relationships Lasting for the Object's Lifetime: Generic Class/Interface

```java
interface Repository<ID, E> {
    void save(ID id, E entity);
    E findById(ID id);
}
```

An implementation may use:

```java
final class MapRepository<ID, E> implements Repository<ID, E> {
    private final Map<ID, E> data = new HashMap<ID, E>();

    @Override
    public void save(ID id, E entity) {
        data.put(id, entity);
    }

    @Override
    public E findById(ID id) {
        return data.get(id);
    }
}
```

Example:

```java
Repository<Long, User> users = new MapRepository<Long, User>();
users.save(42L, new User("Lan"));

User user = users.findById(42L);   // Compiler biết kiểu User
// users.save(42L, "không phải User"); // Lỗi biên dịch
```

`User` here is a domain type defined by the application. The `Long → User` relationship is part of the contract of **a specific repository instance**. Therefore `ID` and `E` are appropriate to declare at the interface/class level.

One point requiring separate design: when not found, `findById` in this example returns `null`. In modern Java, returning `Optional<E>` can express the absent-result case more clearly. `Optional` appeared in Java 8; the type relationship principle for `E` still originates from Java 5.

### 3.2. Relationships Applying Only Within a Single Call: Generic Method

```java
static <T> T choose(boolean selectFirst, T first, T second) {
    return selectFirst ? first : second;
}
```

`T` of this method is independent on each call:

```java
String selected = choose(true, "A", "B");
Integer winner = choose(false, 10, 20);
```

When arguments belong to multiple types without an intended common specific type, the compiler may infer a common supertype such as `Object`. Generics do not automatically assert that two arguments are both `String` just because we want them to be. The type contract must accurately reflect business constraints.

### 3.3. Generic Static Factory

A `static` method cannot use type parameters declared by its enclosing class, but it can declare its own type parameters:

```java
final class Box<T> {
    private final T value;

    private Box(T value) {
        this.value = value;
    }

    public static <U> Box<U> of(U value) {
        return new Box<U>(value);
    }

    public T get() {
        return value;
    }
}

Box<String> text = Box.of("Java");
Box<Integer> number = Box.of(7);
```

`U` connects the argument of `of(U)` with the parameterization of the returned `Box<U>` object. `T` is the type parameter of each `Box<T>`, while `U` belongs specifically to the `of` method. Type inference keeps the calling code concise while still checking the relationship.

## 4. Modeling Relationships Between Multiple Parameters with Wildcards

When needing to **move data** from one collection to another, the signature `void copy(List<Object>, List<Object>)` has a very narrow scope: it does not accept `List<Integer>` even though `Integer` is a subtype of `Object`.

Java generics are invariant: `List<Integer>` is neither a `List<Number>` nor a `List<Object>`. To express the relationship "source supplies values of type `T`, target can accept `T`", use:

```java
static <T> void copy(
        List<? extends T> source,
        List<? super T> target) {
    for (T item : source) {
        target.add(item);
    }
}
```

How to call it:

```java
List<Integer> integers = Arrays.asList(1, 2, 3);
List<Number> numbers = new ArrayList<Number>();

copy(integers, numbers); // Hợp lệ: Integer là Number
```

Explanation:

- `T` names the data type being transferred.
- `? extends T` on the **source** allows reading elements as `T`, even when the actual list holds a subtype of `T`.
- `? super T` on the **target** allows adding `T` values, even when the target list is parameterized by a supertype of `T`.
- There is no cast at the call site and no unchecked cast inside the method.

This is an application of the **PECS — Producer Extends, Consumer Super** principle. It is useful when type variance is part of the contract; there is no need to cram wildcards into every signature.

### Parameter Form Selection Table

| API Need | Typically Suitable Form | Expressed Relationship |
|---|---|---|
| Only count, print, or observe any collection | `Collection<?>` | No need to know the element type |
| Get an element and return the exact same type | `<T> T first(List<T>)` | Input and output share the same `T` |
| Read elements as `Number` | `List<? extends Number>` | Element type is a subtype of `Number` |
| Add `Integer` into a list that can accept it | `List<? super Integer>` | Target is a consumer of `Integer` |
| Transfer data between two related lists | `<T> copy(List<? extends T>, List<? super T>)` | Same data type `T` connects source and target |
| Convert from a source type to another target type | `<S, R>` with a typed converter | Result type `R` is determined by the conversion function |

Do not mechanically replace every `Object` with `T`. What matters is that the type parameter appears at **positions that truly need to be constrained together**.

## 5. Modeling Data Transformation: Two Independent Types `S` and `R`

In a list mapping API, the input and output element types may differ. For example, converting a list of `Integer` IDs into `String` labels.

An uninformative signature:

```java
List<Object> transform(List<Object> source);
```

The caller must cast the result manually and cannot pass `List<Integer>` directly because of generic invariance.

In modern Java, `Function<T, R>` and lambdas (introduced in Java 8) provide a clear way to express this:

```java
static <S, R> List<R> transform(
        List<? extends S> source,
        Function<? super S, ? extends R> mapper) {

    List<R> result = new ArrayList<R>();
    for (S item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}
```

Call example:

```java
List<Integer> ids = Arrays.asList(10, 20, 30);
List<String> labels = transform(ids, id -> "ID-" + id);
```

Reading the signature from left to right:

- `S` is the source type processed by the method.
- `R` is the target type produced by `mapper`.
- `source` supplies elements that can be read as `S`.
- `mapper` accepts `S` (or its supertype) and returns `R` (or its subtype).
- The result is `List<R>`; the call site knows specifically this is `List<String>` in the example.

This type relationship is preserved by the compiler from the input data **through the transformation function** to the returned data, so neither `(List<String>)` nor element casting at the call site is needed.

If writing strictly in Java 5 without `Function`, one can still declare a generic interface `Mapper<S, R>` with method `R apply(S value)`. The difference lies in the standard library utility API, whereas the `S`/`R` type parameter principle has existed since Java 5.

## 6. Bounds Express Required Capabilities of Type `T`

Not every `T` satisfies an operation such as comparing, summing, or extracting an identifier.

For example, when designing a method to find the maximum element, the signature `<T> T maximum(List<T>)` is not sufficient to call `compareTo` on `T`. A bound must be declared:

```java
static <T extends Comparable<? super T>>
T maximum(List<? extends T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }

    T best = values.get(0);
    for (T candidate : values) {
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Example:

```java
Integer largest = maximum(Arrays.asList(3, 9, 5));
String lastAlphabetically = maximum(Arrays.asList("A", "C", "B"));
```

Here:

- `T extends Comparable<? super T>` requires `T` to be comparable via a `Comparable` compatible with `T` or a supertype of `T`.
- `List<? extends T>` allows the source to supply elements readable as `T`.
- The result `T` preserves the relationship with the input element type, giving the caller `Integer` or `String`.

The `Comparable<? super T>` form is more flexible than `Comparable<T>` when a class implements comparability on a meaningful supertype. Bounds should describe **the capabilities the algorithm needs**, avoiding requiring a specific subclass when an interface suffices.

For data containing `null`, the method above needs an explicit contract: reject `null` or define an ordering. A generic bound does not determine `null` policy on its own. Likewise, `Comparable` only guarantees a comparison method exists; it does not guarantee that every class's comparison relation is business-correct.

## 7. Do Not Create "Fake Type Safety" with a Type Parameter Appearing Only in the Result

Look at a misleading API:

```java
// Chữ ký nguy hiểm nếu không có cơ chế xác minh kiểu phù hợp:
static <T> T load(String key);
```

A caller can write:

```java
String name = load("user-age");
Integer age = load("user-age");
```

Both calls can have `T` inferred by the compiler from the **expected result type**, even though they access the same key. If `load` actually just retrieves an `Object` from a data store and does an unchecked cast to `T`, this signature **does not prove** the value matches the requested type.

A flawed implementation typically looks like:

```java
@SuppressWarnings("unchecked")
static <T> T unsafeLoad(Map<String, Object> store, String key) {
    return (T) store.get(key); // Cast unchecked không kiểm tra được T ở đây.
}
```

The program may compile yet fail at the point of use with `ClassCastException`. Note that `@SuppressWarnings("unchecked")` only hides the warning; it does not validate the data.

**Better alternatives:**

1. If the data store has **a uniform element type**, place `T` on the store or repository itself, such as `Repository<ID, E>`.
2. If the result depends on a conversion mechanism, pass a typed `Function<String, T>` or parser; the `T` relationship is tied to the converter.
3. If the available data is `Object` and needs checking against a **specific runtime class**, pass `Class<T>` into the API and call `Class.cast`.
4. If a container stores multiple types by key, design **type-carrying keys** and check consistency at the storage/retrieval boundary, rather than merely declaring `<T> T get(String)`.

A useful rule: check which **data, argument, or contract constrains** the result's `T`. Without such a basis, a generic signature may simply be hiding an unsafe cast.

## 8. When a Runtime Type Is Truly Needed: `Class<T>` and Type Erasure

Java generics use *type erasure*. `List<String>` and `List<Integer>` do not create two distinct `List` classes at runtime. Therefore, having only `T` in the signature does not help check which class a runtime value belongs to.

When needing to check a type representable by `Class`, an API can accept a type token:

```java
static <T> T requireType(Object value, Class<T> expectedType) {
    return expectedType.cast(value);
}
```

Example:

```java
Object value = "Java";

String text = requireType(value, String.class); // Hợp lệ
// Integer count = requireType(value, Integer.class);
// Biên dịch được nhưng ClassCastException khi chạy.
```

The `T` relationship appears in both the input `Class<T>` and the output `T`. `Class.cast` performs a runtime check against the class passed by the caller, eliminating the need for programmer-written unchecked casts.

This has limitations:

- `String.class` or `User.class` can represent a concrete class.
- There is no `List<String>.class`: `Class<List>` cannot check individual elements of a `List<String>`.
- `Class.cast` does not transform data. It only checks whether a value is compatible with the requested runtime type.
- If a JSON string needs to be converted into a complex generic structure, one must use an API with an appropriate type model and a decoder that actually enforces that contract. A single `Class<T>` may not be enough.

**Choose the mechanism by need:** generic type parameters express relationships for the compiler to check; `Class<T>` adds a runtime check when required. The two mechanisms complement each other but do not completely replace one another.

## 9. Complete Example: Repository, Copy, Transform, Maximum, and Runtime Check

Create file `GenericApiDesignDemo.java`. The example below uses generic mechanisms introduced in Java 5 along with APIs still common on modern JDKs. `Optional`, `Function`, and lambdas were added in Java 8; the diamond syntax `<>` comes from Java 7.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

public final class GenericApiDesignDemo {

    static final class User {
        private final String name;

        User(String name) {
            this.name = name;
        }

        String name() {
            return name;
        }
    }

    interface Repository<ID, E> {
        void save(ID id, E entity);
        Optional<E> findById(ID id);
    }

    static final class MapRepository<ID, E> implements Repository<ID, E> {
        private final Map<ID, E> entries = new HashMap<>();

        @Override
        public void save(ID id, E entity) {
            entries.put(
                    Objects.requireNonNull(id),
                    Objects.requireNonNull(entity));
        }

        @Override
        public Optional<E> findById(ID id) {
            return Optional.ofNullable(entries.get(
                    Objects.requireNonNull(id)));
        }
    }

    static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        return values.get(0);
    }

    static <T> void copy(
            List<? extends T> source,
            List<? super T> target) {
        for (T element : source) {
            target.add(element);
        }
    }

    static <S, R> List<R> transform(
            List<? extends S> source,
            Function<? super S, ? extends R> mapper) {
        List<R> result = new ArrayList<>();
        for (S element : source) {
            result.add(mapper.apply(element));
        }
        return result;
    }

    static <T extends Comparable<? super T>>
    T maximum(List<? extends T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }

        T best = values.get(0);
        for (T candidate : values) {
            if (candidate.compareTo(best) > 0) {
                best = candidate;
            }
        }
        return best;
    }

    static <T> T requireType(Object value, Class<T> expectedType) {
        return expectedType.cast(value);
    }

    public static void main(String[] args) {
        Repository<Long, User> users = new MapRepository<>();
        users.save(7L, new User("Mai"));

        User user = users.findById(7L).orElseThrow(
                () -> new IllegalStateException("Không tìm thấy"));
        System.out.println("user = " + user.name());

        List<Integer> ids = Arrays.asList(7, 9);
        List<Number> numbers = new ArrayList<>();
        copy(ids, numbers);
        System.out.println("numbers = " + numbers);

        List<String> labels = transform(ids, id -> "ID-" + id);
        System.out.println("labels = " + labels);
        System.out.println("first = " + first(labels));
        System.out.println("max = " + maximum(ids));

        User checked = requireType(user, User.class);
        System.out.println("checked = " + checked.name());
    }
}
```

Expected output:

```text
user = Mai
numbers = [7, 9]
labels = [ID-7, ID-9]
first = ID-7
max = 9
checked = Mai
```

Each type relationship appears clearly in the code:

| Component | Relationship Guaranteed by Signature |
|---|---|
| `Repository<ID, E>` | Key type ID and entity type E are consistent across methods |
| `Optional<E> findById(ID)` | Present result is E; absence is represented by Optional |
| `<T> T first(List<T>)` | List element type is preserved in the result |
| `<T> copy(List<? extends T>, List<? super T>)` | Element type from source can be added to target |
| `<S, R> List<R> transform(..., Function<? super S, ? extends R>)` | Converter determines result type R |
| `<T extends Comparable<? super T>> T maximum(...)` | T has appropriate comparability; result remains T |
| `<T> T requireType(Object, Class<T>)` | Runtime checks the class corresponding to T via type token |

The example has no manual casting at call sites. The compiler preserves type relationships across methods; `Class.cast` is used only at boundaries that truly require runtime type verification.

**Example limitation:** `MapRepository` illustrates type relationships, not a concurrent data store or durable persistence system. In production code, appropriate concurrency, data lifecycle, and error-handling policies are required. Those factors are independent of designing generic type parameters.

## 10. Designs That Commonly Cause Loss of Type Safety

### 10.1. Returning `Object` and Requiring All Callers to Cast

```java
Object getValue(String id); // Caller phải đoán kiểu.
```

**Improvement:** put the data type into the interface/class like `Repository<ID, E>`, or into a verifiable parameter like `Class<T>` when the data does not share a single type.

### 10.2. Returning Generic `T` Without a Source Guaranteeing the Type

```java
<T> T get(String id); // Không cho thấy T gắn với khóa id như thế nào.
```

**Improvement:** identify the real type relationship: a homogeneous container `Store<T>`, a typed key `Key<T>`, a typed parser/factory, or `Class<T>` with runtime checking.

### 10.3. Misusing `List<Object>` to Accept Lists of Any Type

```java
void print(List<Object> values);
```

`List<String>` cannot be passed directly to this method. If only reading or printing any list, `List<?>` is more suitable. If preserving the element type in the result, use `<T>`; if reading a supertype or writing a subtype, use bounded wildcards.

### 10.4. Returning a Wildcard When the Caller Needs to Retain a Specific Type

```java
List<?> convert(List<String> source);
```

If the output is in fact always `List<Integer>`, declare `List<Integer>`. If the output is determined by a conversion function, use `<S, R> List<R> transform(...)`. Returning `List<?>` is valid but causes the caller to lose necessary type information.

### 10.5. Adding Too Many Type Parameters That Carry No Relationship

```java
static <T> int count(Collection<T> values) {
    return values.size();
}
```

This method is valid, yet `T` does not connect to the result or any other constraint. The following signature states the intent more clearly:

```java
static int count(Collection<?> values) {
    return values.size();
}
```

This is a useful design guideline, **not** a mandatory syntax rule: sometimes a type parameter appearing in a single position is still useful if it participates in bounds, inference constraints, or other API contracts.

### 10.6. Assuming Generics Automatically Validate Data After Type Erasure

```java
// Không thể kiểm tra trực tiếp mọi phần tử bằng:
 // value instanceof List<String>
```

Generic arguments generally do not remain a fully checkable runtime type. Avoid using raw types/unchecked casts to conceal data contract shortcomings. If an externally supplied list needs verification, check or decode each element according to the type expected by the application.

## 11. Step-by-Step Generic API Design Strategy

When defining a new API, you can follow this process:

1. **Write the business contract in words.** For example: "Find an entity by ID", "Convert source elements to target elements", "Copy elements from source to a compatible target".
2. **Name the independent types.** For example `ID` and `E` for a repository, `S` and `R` for a transformation.
3. **Use the same name in positions that must be linked.** `E` appears in `save(E)` and `findById(...): E`; `R` appears in the mapper output and the result list.
4. **Add bounds only when the algorithm demands them.** For example `Comparable<? super T>` for comparison; no need to force every `T` to extend a specific business class.
5. **Use wildcards at read/write boundaries when useful.** `? extends T` on the source and `? super T` on the target express variance relationships verifiably.
6. **Identify runtime requirements separately.** `Class<T>`/parser/factory are useful when data must be checked or created at runtime; merely writing `<T>` does not carry a runtime type token.
7. **Try calling the API with different types.** If `List<Integer>`, `List<Number>`, and `Repository<Long, User>` work according to the contract and the compiler rejects wrong combinations, the design has a sound foundation.

Note: generics do not automatically solve other errors such as `null`, ordering, access permissions, concurrency, and invalid input data. Those properties require separate contracts and checks alongside type relationships.

## 12. Practice Exercises and Suggested Solutions

### Exercise 1 — Eliminating Casts in a Repository

Given:

```java
interface Repository {
    void save(Object id, Object entity);
    Object find(Object id);
}
```

Redeclare the interface with two type parameters so that a `Repository<Long, User>` accepts only `Long` keys and `User` entities, while `find` returns `User`.

**Suggested solution:**

```java
interface Repository<ID, E> {
    void save(ID id, E entity);
    E find(ID id);
}
```

The compiler will reject `save` receiving an entity type incompatible with the `E` declared by the repository.

### Exercise 2 — Distinguishing `?` and `T`

Choose suitable signatures:

- A method that accepts any list and returns its length.
- A method that accepts a list with element type `T` and returns the last element of that same type.

**Suggested solution:**

```java
static int size(List<?> values) {
    return values.size();
}

static <T> T last(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(values.size() - 1);
}
```

In `size`, there is no need to carry the element type to the result; in `last`, `T` connects input to output.

### Exercise 3 — Designing a Two-Type Transformation Function

Write a method that accepts `List<Integer>` and a function converting `Integer` to `String`, returning `List<String>` without casting at the caller. Then generalize the signature to support arbitrary source `S` and target `R`.

**Hint:** Use `<S, R>` and `Function<? super S, ? extends R>` as in Section 5. Try:

```java
List<Integer> ids = Arrays.asList(2, 4, 6);
List<String> labels = transform(ids, id -> "#" + id);
```

### Exercise 4 — Is a Generic Signature Truly Safe?

Analyze:

```java
static <T> T fromStore(String key) {
    // Giả sử dữ liệu thực lấy từ Map<String, Object>.
    throw new UnsupportedOperationException();
}
```

Does `String text = fromStore("age")` prove the value is a `String`? **No.** The result is inferred from context, yet the signature provides no constraint or runtime check guaranteeing the data carries that type. Redesign using a homogeneous repository, typed keys, or a `Class<T>` token with verification.

### Exercise 5 — Type Relationships and Write Limits

Explain why:

```java
List<Integer> source = Arrays.asList(1, 2);
List<Number> target = new ArrayList<Number>();
copy(source, target); // Hợp lệ với copy(List<? extends T>, List<? super T>)
```

Yet the following assignment is invalid:

```java
// List<Number> wrong = source;
```

**Answer:** `List<Integer>` is not a subtype of `List<Number>` due to generic invariance. The `copy` method does not need to treat the two lists as the same type; it describes the relationship of reading from a subtype source and writing into a supertype target using bounded wildcards.

## 13. Key Takeaways

- The goal of generic design is to **express real type relationships in the API signature**, so the compiler verifies inputs, outputs, and collaborating objects.
- Use a generic class/interface when the type relationship spans the object's lifetime; use a generic method when the relationship belongs only to a single call.
- Use named `<T>` when needing to link multiple type positions; `?` fits when code does not need to know or preserve a type name. Bounded wildcards help express producer/consumer relationships.
- `<S, R>` describes a transformation from a source type to a target type. Bounds like `<T extends Comparable<? super T>>` describe required algorithmic capabilities.
- A `<T> T` result **does not create type safety on its own** if no data or check constrains `T`. When runtime verification is needed, use `Class<T>` or an appropriate decoder tool.
- The generic mechanisms introduced in Java 5 remain the foundation of modern Java. Later API additions such as `Optional` and `Function` help express data contracts more clearly without altering core type rules.

### References

- [Java Language Specification — Parameterized Types and Type Arguments (Section 4.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5).
- [Java Language Specification — Type Parameters (Section 4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4).
- [Java Language Specification — Generic Methods (Section 8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4) and [Type Inference (Chapter 18)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html).
- [Java API — `Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html), [`Function<T, R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html), and [`Class<T>.cast()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#cast(java.lang.Object)).
