# Building a Generic API with Type Bounds and Wildcards

## 1. Goals of a Generic API

Generics allow an API to clearly describe the data types it accepts, stores, and returns. The compiler checks type relationships at compile time, so API users need fewer casts and can catch many errors before running the program.

A good generic API needs to solve three things:

- **Expressing the type contract:** accurately describing the kind of data the API handles.
- **Enabling reuse:** the same abstraction works with many types that have an appropriate relationship.
- **Constraining valid operations:** type bounds and wildcards specify which capabilities the API requires from the input type.

This lesson focuses on how to design APIs with type parameters, type bounds, wildcards, and variance. This is the Java 5 foundation still used in the Collections Framework, concurrency utilities, enterprise libraries, and modern Java code.

The code snippets illustrate contracts or method fragments; imports are omitted when they do not affect the main focus. Public top-level types that need to reside in separate source files have their filenames noted in comments.

## 2. From Untyped APIs to Generic APIs

An API without generic types often has to return Object, forcing the caller to cast and bear the risk of type mismatches:

```java
public final class ObjectBox {
    private Object value;

    public void set(Object value) {
        this.value = value;
    }

    public Object get() {
        return value;
    }
}
```

The caller must cast and errors only appear at runtime:

```java
ObjectBox box = new ObjectBox();
box.set("Java");

String language = (String) box.get();
```

With a generic type, the type is specified when creating the object:

```java
public final class Box<T> {
    private T value;

    public void set(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}

Box<String> box = new Box<String>();
box.set("Java");

String language = box.get();
```

The compiler checks that Box<String> only accepts String according to the type contract. No cast is needed when retrieving data.

Raw types can still appear at compatibility boundaries with legacy libraries, but should not be used to design new APIs.

## 3. Reading Type Parameter Syntax

In the declaration Box<T>, T is a type parameter. It represents a concrete type chosen by the caller when using the class or interface.

Commonly used names:

| Name | Common Meaning |
|---|---|
| T | Type |
| E | Element |
| K | Key |
| V | Value |
| N | Number |
| R | Result |
| ID | Identifier |

These are naming conventions, not keywords. For large APIs, choose names that express the domain role instead of using single letters when type relationships are complex.

A class can have multiple type parameters:

```java
public final class Pair<K, V> {
    private final K key;
    private final V value;

    public Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }

    public K getKey() {
        return key;
    }

    public V getValue() {
        return value;
    }
}
```

Pair<String, Integer> represents a key/value pair with two independent types.

## 4. Type Parameters and Concrete Types

When declaring Box<String>, the compiler checks calls based on String. A type parameter can appear in fields, parameters, return values, local variables, and other type arguments.

```java
public interface Store<T> {
    void save(T value);
    T find();
    List<T> findAll();
}
```

The contract states that Store stores and returns the same type T. If a method needs another type independent of T, you can declare a separate generic method instead of adding an unnecessary type parameter to the entire class.

Do not use primitive types as type arguments. Use wrappers such as Integer, Long, Boolean, or Double when a generic container is needed.

## 5. Generic Methods

A generic method declares its type parameter right before the return type. It can appear in a non-generic class or an already generic class. The example is a method fragment placed in a utility class:

```java
public static <T> T first(List<T> values) {
    if (values == null || values.isEmpty()) {
        return null;
    }

    return values.get(0);
}
```

The compiler usually infers T from the passed argument. For example:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

String firstName = first(names);
```

The method first in the example returns null when the list is null or empty; if the contract does not allow null, choose an exception or a clear result abstraction and document it in Javadoc.

A method gets a new type parameter for each invocation. Do not declare a generic method just to rename an already known type; only use it when the type relationship genuinely needs to be generalized.

## 6. Type Inference and Calling Generic Methods

Suppose the utility class GenericMethods has the method identity:

```java
public final class GenericMethods {
    private GenericMethods() {
    }

    public static <T> T identity(T value) {
        return value;
    }
}
```

Callers usually do not have to write explicit type arguments:

```java
String name = GenericMethods.<String>identity("Lan");
Integer number = GenericMethods.identity(Integer.valueOf(10));
```

The first form explicitly specifies T as String; the second lets the compiler infer T as Integer.

If the compiler cannot infer a single matching type, you may need to specify the type argument explicitly or clarify the variable/argument types. Do not rely on overly complex inference to create a hard-to-read API.

Type inference capabilities improved in later Java versions. When needing to run on Java 5, design examples and source according to that baseline's compiler rules; do not make new syntax a prerequisite for understanding the generic contract.

## 7. Type Bounds with extends

Type bounds restrict which types are allowed to substitute for a type parameter. For example:

```java
public final class NumericBox<T extends Number> {
    private final T value;

    public NumericBox(T value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }
}
```

T extends Number allows Number and subtypes such as Integer, Long, Double, and BigDecimal. Thanks to the bound, the compiler allows calling methods declared on Number.

Without a bound, the compiler only knows T is some arbitrary type and does not allow calling doubleValue().

The keyword extends is also used when bounding a type parameter by an interface; do not replace it with implements.

## 8. Multiple Type Bounds

A type parameter can have an intersection bound:

```java
public static <T extends Number & Comparable<T>> T larger(
        T left,
        T right) {

    return left.compareTo(right) >= 0 ? left : right;
}
```

T must both be a Number and implement Comparable<T>. If the bound includes a class, the class must come first; the remaining bounds are interfaces.

```java
<T extends BaseRecord & Serializable & Comparable<T>>
```

You cannot declare two independent class bounds in the same intersection bound. Design multiple bounds only when the method genuinely needs those capabilities; overly tight bounds reduce the number of types that can use the API.

## 9. Recursive Bounds and Comparable

A common pattern is T extends Comparable<? super T>:

```java
public static <T extends Comparable<? super T>> T max(
        Collection<? extends T> values) {

    if (values == null || values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }

    Iterator<? extends T> iterator = values.iterator();
    T largest = iterator.next();

    while (iterator.hasNext()) {
        T candidate = iterator.next();

        if (candidate.compareTo(largest) > 0) {
            largest = candidate;
        }
    }

    return largest;
}
```

The bound states that T can be compared with T or a supertype of T. ? super T helps accept Comparable declared on a superclass.

This pattern is useful when designing sorting APIs, finding min/max, or data structures based on natural ordering. Comparator remains the choice when ordering needs to vary by context.

## 10. Bounds for Identifiers and Repositories

A repository API may require entities to provide an identifier:

```java
// Identifiable.java
public interface Identifiable<ID> {
    ID getId();
}
```

```java
// Repository.java
public interface Repository<ID, T extends Identifiable<ID>> {
    T findById(ID id);
    void save(T entity);
    void deleteById(ID id);
}
```

T extends Identifiable<ID> guarantees the entity has a method returning ID of the same type as the lookup and delete parameters.

Example implementation:

```java
// Order.java
public final class Order implements Identifiable<String> {
    private final String id;

    public Order(String id) {
        this.id = id;
    }

    public String getId() {
        return id;
    }
}
```

```java
// OrderRepository.java
public interface OrderRepository
        extends Repository<String, Order> {
}
```

The contract does not force ID to be String. Another repository can use Long or UUID without changing the abstraction.

## 11. Invariance of Generic Types

Generic types in Java are invariant. Even though Integer is a subtype of Number, List<Integer> is not a subtype of List<Number>:

```java
List<Integer> integers = new ArrayList<Integer>();

// Không hợp lệ:
// List<Number> numbers = integers;
```

If the assignment above were allowed, the caller could add a Double to a list that only holds Integer. Invariance protects the type safety of collections.

Do not confuse the subtype relationship of elements with the subtype relationship of containers. Wildcards are the tool for expressing how a container is used in terms of reading/writing.

## 12. Upper-Bounded Wildcard: ? extends T

List<? extends Number> can reference List<Integer>, List<Long>, or List<Double>:

```java
List<? extends Number> numbers =
        new ArrayList<Integer>();

Number value = numbers.get(0);
```

Elements can be read as Number because every accepted type is a subtype of Number.

You cannot add an arbitrary Integer or Double:

```java
List<? extends Number> numbers =
        new ArrayList<Integer>();

// Không hợp lệ:
// numbers.add(Integer.valueOf(1));
// numbers.add(Double.valueOf(2.0));
```

The compiler does not know whether the specific element type is Integer or Double. null is a type-system exception, though you generally should not add null to collections.

Use an upper-bounded wildcard when the API primarily reads data from a source providing subtypes.

## 13. Lower-Bounded Wildcard: ? super T

List<? super Integer> can reference List<Integer>, List<Number>, or List<Object>:

```java
List<? super Integer> destination =
        new ArrayList<Number>();

destination.add(Integer.valueOf(10));
destination.add(Integer.valueOf(20));

Object value = destination.get(0);
```

You can add Integer because every valid target type can hold Integer. When reading, the compiler only guarantees the result is Object because the concrete type could be Integer, Number, or Object.

Use a lower-bounded wildcard when the API needs to take values of type T and write them into a storage container that can hold T.

## 14. Unbounded Wildcard: ?

List<?> represents a list of an unknown element type:

```java
public static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

The method can accept List<String>, List<Integer>, or List<Order>. It can read each element as Object, but cannot add an arbitrary value because the element type is unknown.

An unbounded wildcard is not the same as a raw type. List<?> still preserves type safety; raw List bypasses generic checking and can produce unchecked warnings.

When no relationship is needed between the element type and another parameter/return value, a wildcard usually expresses the API better than declaring an unused type parameter.

## 15. The PECS Rule: Producer Extends, Consumer Super

PECS is a mnemonic when designing wildcards:

- **Producer Extends:** a source providing T should use ? extends T.
- **Consumer Super:** a destination receiving T should use ? super T.

Example copy API:

```java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source) {

    for (T value : source) {
        destination.add(value);
    }
}
```

The source can be List<Integer> when T is Number; the destination can be List<Number> or List<Object>. The method reads T from source and writes T into destination.

PECS is a guideline, not a rule to apply mechanically. If a method needs to read and write the same concrete type or maintain a relationship across multiple parameters, a type parameter may be clearer than a wildcard.

## 16. Choosing Between Wildcards and Type Parameters

The following two signatures do not share the same purpose:

```java
public static void print(List<?> values) {
    // Không cần biết element type cụ thể.
}

public static <T> T first(List<T> values) {
    return values.isEmpty() ? null : values.get(0);
}
```

The print method needs no other type relationship, so it uses a wildcard. The first method must return the exact element type of the list, so it needs T.

Some indicators:

| Need | Declaration |
|---|---|
| Only read elements of an unknown type | List<?> |
| Read subtypes of T | List<? extends T> |
| Write T into a collection of T or supertype | List<? super T> |
| Link types of multiple parameters | Generic method <T> |
| Return the same type as an argument | Generic method <T> T |
| Constrain capabilities of a type | <T extends Bound> |

Do not add wildcards to every parameter just to make signatures flexible. Deeply nested wildcards can make an API hard to understand and hard to use.

## 17. Wildcards in Input Parameters and Return Types

Wildcards are usually useful in input parameters because they broaden the types callers can pass. In return values, wildcards can leave callers unsure of the exact type to work with.

For example, an API returning List<? extends Number> often makes it hard for the caller to add elements or assign to List<Number>. If the API owns the collection and can determine the element type, prefer returning List<T>.

Use a wildcard in a return type when an unknown concrete type is an intentional part of the contract, such as an API reading heterogeneous data. Do not use it to hide the fact that the API has not yet defined its model.

## 18. Wildcard Capture and Helper Methods

When accepting List<?>, you sometimes need to perform an operation requiring the same element type in multiple places. You can use a generic helper so the compiler captures the unknown type:

```java
public static void swap(List<?> values, int left, int right) {
    swapCaptured(values, left, right);
}

private static <T> void swapCaptured(
        List<T> values,
        int left,
        int right) {

    T temporary = values.get(left);
    values.set(left, values.get(right));
    values.set(right, temporary);
}
```

The helper does not need to know the concrete T. The compiler assigns a consistent captured type for the elements within the call.

This pattern is useful when writing a utility that accepts a wildcard but needs to operate internally with a consistent type parameter.

## 19. Generic Methods with Comparator

Comparator lets an API accept an external comparison strategy. This is a method fragment placed in a utility class:

```java
public static <T> T max(
        Collection<? extends T> values,
        Comparator<? super T> comparator) {

    if (values == null || values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }

    Iterator<? extends T> iterator = values.iterator();
    T largest = iterator.next();

    while (iterator.hasNext()) {
        T candidate = iterator.next();

        if (comparator.compare(candidate, largest) > 0) {
            largest = candidate;
        }
    }

    return largest;
}
```

The collection can supply subtypes of T; the comparator can compare T or a supertype of T. This combination of upper and lower bounds is very common in standard APIs.

Do not create a new Comparator in each loop iteration if the comparator can be reused. The contract should specify null handling, stable ordering, and behavior when the collection is empty.

## 20. Generic Factories and Dependency Injection

A generic API does not necessarily create objects with new T(), because Java does not allow instantiating a type variable directly. It can accept a factory supplied by the caller. The two types below belong in two separate files:

```java
public interface Factory<T> {
    T create();
}
```

```java
public final class Factories {
    private Factories() {
    }

    public static <T> T create(Factory<T> factory) {
        if (factory == null) {
            throw new IllegalArgumentException("factory is required");
        }

        return factory.create();
    }
}
```

This lets the caller decide constructors, dependencies, and lifecycle. It also avoids forcing the API to use reflection to guess how to instantiate objects.

In modern applications, a dependency injection framework can provide a factory/provider abstraction. Choose an abstraction consistent with the architecture, and do not add an extra factory layer if there is no need.

## 21. Class<T> as a Type Token

Type erasure prevents generic type arguments from being preserved in full as separate runtime types. When an API needs to know the runtime class, it can accept Class<T>:

```java
public static <T> T cast(
        Object value,
        Class<T> expectedType) {

    if (expectedType == null) {
        throw new IllegalArgumentException("expectedType is required");
    }

    return expectedType.cast(value);
}
```

Callers pass String.class or Order.class; Class.cast checks the value and returns T. This type token works well for a concrete class.

Class<List<String>> cannot be represented directly because generic type arguments are erased. If you need to describe nested parameterized types, use a framework's type descriptor abstraction or design appropriate metadata yourself.

## 22. What Generics Cannot Do at Runtime

Due to type erasure, several operations are illegal:

```java
class GenericStore<T> {
    // Không hợp lệ: new T()
    // T value = new T();

    // Không hợp lệ: T.class
    // Class<T> type = T.class;

    // Không hợp lệ: tạo array của T
    // T[] values = new T[10];
}
```

Other limitations include:

- Cannot use instanceof List<String>; you can check instanceof List<?>.
- Cannot overload methods that differ only in generic type arguments after erasure.
- Cannot declare a static field whose type is a class type parameter such as static T current.
- Cannot create a generic class that directly extends Throwable.
- Cannot use primitives as type arguments.

These are limitations of the Java generic model, not a reason to revert to raw types. Design APIs around the guarantees the compiler can check.

## 23. Generic Arrays and Heap Pollution

Arrays retain their component type at runtime and have covariance, whereas generic collections are invariant. This difference makes generic arrays hard to keep type-safe.

```java
Number[] values = new Integer[2];

// Ném ArrayStoreException lúc chạy:
// values[0] = Double.valueOf(1.5);
```

With generic types, do not directly create new T[]. If an API needs to store a list of elements, use List<T>; if the caller provides a concretely typed array, accept T[] as a parameter and do not expose an improperly typed array.

Heap pollution occurs when a variable of a parameterized type refers to an object whose actual elements do not match that type, often due to raw types, unchecked casts, or generic varargs. Avoid suppressing warnings broadly; address the root cause and only suppress at a narrow point proven safe.

## 24. Generic Varargs and Modern APIs

Varargs are represented as arrays. When combined with non-reifiable generic types, warnings or heap pollution can arise:

```java
static <T> List<T> asList(T... values) {
    return Arrays.asList(values);
}
```

Do not assume the runtime array knows the exact T. Do not modify the varargs array or return it externally if doing so could let callers insert elements of the wrong type.

`@SafeVarargs` was added in Java 7; do not use it as part of a Java 5 baseline API. On modern Java, only use this annotation when the method is genuinely safe according to its contract and the compiler allows it on that kind of method.

If an API needs a mutable generic collection, accepting Collection<? extends T> or List<? extends T> is usually clearer and safer than generic varargs.

## 25. Erasure and Method Signatures

The compiler removes type parameters via erasure. For example:

```java
public void process(List<String> values) {
}

public void process(List<Integer> values) {
    // Không hợp lệ: hai method có cùng erased signature.
}
```

After erasure, both parameters are List. The JVM cannot distinguish two overloads based solely on the generic element type.

When overloading is needed, the difference must lie in the method name or parameters with different erased types. Do not rely on generic type arguments to create an overload that bytecode cannot represent.

## 26. Bridge Methods and Generic Overriding

The compiler may generate bridge methods to preserve polymorphism after type erasure. The interface and implementation below belong in two separate files:

```java
// Handler.java
public interface Handler<T> {
    void handle(T value);
}
```

```java
// StringHandler.java
public final class StringHandler implements Handler<String> {
    public void handle(String value) {
        System.out.println(value);
    }
}
```

In source, StringHandler implements handle(String). Due to erasure of Handler, the compiler generates an appropriate bridge method so calls through Handler still dispatch properly.

Bridge methods are a compiler/bytecode detail. When using reflection or a profiler, you may see synthetic/bridge methods; do not treat them as business APIs to call directly.

## 27. Do Not Use Raw Types in New APIs

Raw types bypass generic checking:

```java
List values = new ArrayList();
values.add("Java");
values.add(Integer.valueOf(5));

String first = (String) values.get(0);
```

Raw types can produce unchecked warnings and cause type errors to surface late at casts. Use List<?> if you need to accept a list of unknown element type, or List<T> if the API needs to preserve a concrete type.

At legacy library boundaries, isolate raw types in a small adapter, validate data, and convert to generic types immediately upon receipt. Do not let raw types leak through service/repository contracts.

## 28. Wildcards and Nullability

Generic types do not by themselves describe whether a value can be null. List<String> states that elements are expected to be String, but does not by itself forbid a null list or null elements.

If null is invalid, check at the API boundary and document the contract clearly. You may use nullness annotations chosen by the project ecosystem, but such annotations require tooling or a runtime policy to enforce; Java 5 generics alone do not provide null-safety.

Do not use wildcards to avoid defining a null contract. Type variance and nullability are two separate concerns.

## 29. Designing Batch and Bulk Operation APIs

A batch API can accept a collection of subtypes:

```java
public interface BatchWriter<T> {
    void writeAll(Iterable<? extends T> values);
}
```

If the implementation only reads elements from Iterable to write them as T, an upper bound allows callers to pass an Iterable of subtypes.

If the API needs to place T into a destination collection, use a lower bound:

```java
public static <T> void appendAll(
        Collection<? super T> destination,
        Iterable<? extends T> source) {

    for (T value : source) {
        destination.add(value);
    }
}
```

The contract should define behavior when source is null, elements are null, writing fails mid-way, and the destination collection does not support mutation. Wildcards only solve type relationships; they do not define transactions or atomicity.

## 30. APIs Returning Generic Collections

When an API creates a collection that it owns, it should return a concrete element type:

```java
public List<Order> findOpenOrders() {
    List<Order> result = new ArrayList<Order>();
    // Nạp các Order đang mở.
    return result;
}
```

There is no need to return List<? extends Order> if the implementation already knows the element type is Order. Callers can iterate, pass the collection to other APIs, and work against a clearer contract.

If returning an unmodifiable view, document its unmodifiable nature and whether the view reflects changes from the underlying source. A generic type does not state whether a collection is mutable.

## 31. Generic APIs and Checked Exceptions

A type parameter can bound an exception type so a method declares the exact error the caller must handle:

```java
public interface Operation<T, E extends Exception> {
    T execute() throws E;
}
```

Callers can pick a concrete Exception subtype. This is a way to describe an error contract at compile time, but it does not turn exceptions into result types and does not replace domain error classification.

Java does not allow declaring a generic exception class extending Throwable. If a flexible error model is needed, consider a non-generic exception hierarchy or a well-designed result abstraction.

## 32. Generic Enum Utilities with Self-Bounds

Enums in Java can use a recursive bound:

```java
public static <E extends Enum<E>> E next(
        E value) {

    if (value == null) {
        throw new IllegalArgumentException("value is required");
    }

    E[] constants = value.getDeclaringClass().getEnumConstants();
    if (constants == null || constants.length == 0) {
        throw new IllegalArgumentException("enum has no constants");
    }

    int nextIndex = (value.ordinal() + 1) % constants.length;
    return constants[nextIndex];
}
```

E extends Enum<E> constrains E to be an enum type matching itself. This is a self-bound pattern used in standard APIs.

The example illustrates how to declare the bound and does not encourage using ordinal as a business code or for persistent storage. Enum order is a declaration-order detail and can change when source code is edited.

## 33. Organizing Generic APIs by Contract Layers

When designing public APIs, separate roles:

- **Domain type:** represents concrete entities/value objects.
- **Generic contract:** defines shared operations.
- **Implementation:** executes persistence, in-memory storage, or remote calls.
- **Adapter:** converts data types at system boundaries.
- **Policy:** defines validation, authorization, and transactions.

Do not push every concern into generic type parameters. A generic repository should not try to model transactions, security principals, retry strategies, and serialization just by adding more type parameters.

If a type parameter does not make the contract clearer, remove it. Good generic APIs usually have few type parameters and just enough bounds.

## 34. Comprehensive Example: Catalog API

Suppose an application manages multiple kinds of catalog items that have identifiers and needs to look them up, save in batches, and pick the largest element by a comparator.

Model contract:

```java
// CatalogItem.java
public interface CatalogItem<ID> {
    ID getId();
}
```

```java
// Product.java
public final class Product implements CatalogItem<String> {
    private final String id;
    private final String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Generic repository:

```java
public interface CatalogRepository<
        ID, T extends CatalogItem<ID>> {

    T findById(ID id);

    void save(T item);

    void saveAll(Iterable<? extends T> items);

    List<T> findAll();
}
```

Utilities working with sources/destinations and comparators:

```java
public final class CatalogAlgorithms {
    private CatalogAlgorithms() {
    }

    public static <T> void copyItems(
            Iterable<? extends T> source,
            Collection<? super T> destination) {

        for (T item : source) {
            destination.add(item);
        }
    }

    public static <T> T max(
            Collection<? extends T> items,
            Comparator<? super T> comparator) {

        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }

        Iterator<? extends T> iterator = items.iterator();
        T best = iterator.next();

        while (iterator.hasNext()) {
            T candidate = iterator.next();
            if (comparator.compare(candidate, best) > 0) {
                best = candidate;
            }
        }

        return best;
    }
}
```

In this design:

- T is the item that the repository stores and returns.
- ID is the identifier type corresponding to the item.
- Iterable<? extends T> allows batch inputs containing subtypes.
- Collection<? super T> allows writing T into a collection of T or a supertype.
- Comparator<? super T> allows a comparator accepting T or a supertype of T.

The API does not need to know Product as the only class. Another catalog can use Book, Asset, or another CatalogItem type.

## 35. Using the Catalog API

Callers can use the repository with concrete types:

```java
CatalogRepository<String, Product> products =
        createProductRepository();

Product product = products.findById("P-100");

List<Product> imported = new ArrayList<Product>();
imported.add(new Product("P-101", "Keyboard"));
imported.add(new Product("P-102", "Monitor"));

products.saveAll(imported);
```

Callers do not need to cast results from the repository. If an incompatible batch type is passed, the compiler catches it at compile time.

The function createProductRepository() is an application factory. Creating the repository may depend on a database, transaction manager, or test double; do not let the generic contract decide dependency lifecycles.

## 36. Testing the Generic Contract

Testing a generic API requires both runtime tests and compile-time tests:

### Compile-time checks

- Repository<String, Product> accepts Product and String ID.
- Repository<String, Product> rejects Long IDs.
- saveAll(Iterable<? extends Product>) accepts an iterable of Product subtypes.
- Collection<? super Product> accepts collections of Product, CatalogItem<String>, or Object.
- A comparator for a supertype of Product can be passed to the max API.
- The API does not require raw types or unchecked casts from the caller.

### Runtime checks

- findById returns the right entity or the defined not-found behavior.
- saveAll handles empty collections and large sources.
- Comparator determines the right ordering.
- Null input and null elements follow the contract.
- Mid-batch failures are handled according to transaction policy.
- The API does not expose mutable internal collections unintentionally.

Some negative cases cannot be written as normal running unit tests because the code does not compile. You can use separate compilation tests or check source samples expected to be rejected by the compiler.

## 37. Documenting Type Parameters

Javadoc should describe the meaning and constraints of each type parameter:

```java
/**
 * Repository cho entity có identifier.
 *
 * @param <ID> kiểu identifier của entity
 * @param <T> entity được lưu, phải cung cấp ID
 */
public interface Repository<ID, T extends Identifiable<ID>> {
    /**
     * Tìm entity theo identifier.
     *
     * @param id identifier cần tìm
     * @return entity hoặc null nếu không tìm thấy
     */
    T findById(ID id);
}
```

Document null behavior, exceptions, mutability, thread safety, and transaction boundaries. A generic signature only describes type relationships; it does not replace behavioral contracts.

If a public API has deeply nested wildcards, add call examples so users understand which types are accepted and what type the return value has.

## 38. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using raw types in new APIs | Loss of type safety and unchecked warnings | Use type parameters or wildcards |
| Using List<Subtype> instead of List<? extends Base> | Callers cannot pass lists of subtypes | Choose upper bound when API only reads |
| Using List<Base> as parameter accepting all subtypes | Invariance blocks List<Subtype> | Use appropriate wildcards |
| Using ? extends when needing to add T | Compiler does not know concrete element type | Use ? super T for consumers |
| Using ? super while expecting to read back T | Result is only guaranteed to be Object | Use a type parameter or concrete type |
| Declaring an unused type parameter | Unnecessarily complex API | Use a wildcard |
| Returning overly broad wildcards | Difficult for callers to use results | Return a concrete type when known |
| Overly tight bounds | Many valid types are excluded | Require only capabilities the method truly needs |
| Creating new T or T[] | Illegal due to type erasure | Use a factory or collection |
| Overloading differing only by generic arguments | Erased signatures collide | Rename or differ by runtime parameter |
| Suppressing unchecked warnings class-wide | Hides type-safety bugs | Narrow suppression and explain |
| Unsafe generic varargs | Heap pollution | Collection parameter or prove safety |
| Using enum ordinal as ID | Data changes when enum order changes | Explicit stable code |
| Using Class<T> for nested generic types | Does not retain full type arguments | Appropriate type descriptor |

## 39. Generic API Review Checklist

- [ ] Each type parameter has a clear role and is used in the contract.
- [ ] Bounds only require capabilities the method genuinely needs.
- [ ] When there are multiple bounds, any class bound precedes interface bounds.
- [ ] The API distinguishes invariance of generic containers from element subtyping.
- [ ] Wildcards are chosen according to read/write direction of the parameter.
- [ ] Generic methods are used when types must be linked across multiple positions.
- [ ] Return types are concrete when the API knows the element type.
- [ ] No unnecessary raw types or unchecked casts are created.
- [ ] No assumption is made that generic type arguments exist in full at runtime.
- [ ] No unsafe generic arrays or generic varargs are created.
- [ ] Null, mutability, ordering, exception, and thread-safety contracts are documented.
- [ ] Compile-time negative cases are verified.
- [ ] The API is compatible with the JDK baseline and consumer libraries.
- [ ] Type parameters and wildcards have Javadoc along with usage examples.

## 40. Practical Exercises

**Context:** Build a catalog management API for multiple asset types: Product, Book, and ServicePlan. Each item has an identifier; the API needs to save, find, batch-import, and select items by comparator.

### Part A — Designing the Type Model

1. Create CatalogItem<ID> with a getId method.
2. Create Product and Book implementing CatalogItem with different IDs.
3. Create CatalogRepository<ID, T extends CatalogItem<ID>>.
4. Write an implementation using a generically typed Map.
5. Verify the compiler rejects an incorrect ID type.

### Part B — Designing Wildcards

1. Write saveAll accepting Iterable<? extends T>.
2. Write copyItems accepting an extends source and a super destination.
3. Write max accepting Collection<? extends T> and Comparator<? super T>.
4. Write printAll accepting List<?>.
5. Write swap(List<?>) using a wildcard capture helper.

### Part C — Type Bounds

1. Write a max method using Comparable<? super T>.
2. Write a generic method with multiple bounds.
3. Write a repository API requiring entities to have an identifier.
4. Explain why a class bound must precede interface bounds.
5. Point out where overly tight bounds reduce reusability.

### Part D — Type Erasure and Safety

1. Identify why new T, T.class, and new T[] operations are invalid.
2. Create an example of overload clash after erasure.
3. Distinguish List<?> from raw List.
4. Explain array covariance and generic invariance.
5. Analyze the risk of heap pollution from generic varargs.

### Part E — Testing and Documentation

1. Write unit tests for batching, lookup, and comparators.
2. Create compile-time negative cases.
3. Write Javadoc for each type parameter.
4. Describe null, mutability, exception, and thread safety.
5. Evaluate the API from the caller's perspective: are casts or raw types required?

**Deliverables:** type relationship diagram, generic interfaces, catalog implementation, utility class with wildcards, compile-time cases, unit tests, and Javadoc.

## 41. Key Takeaways

- Generics bring type relationships into API contracts and let the compiler check them before runtime.
- Type bounds use extends to constrain capabilities of a type parameter; multiple bounds form an intersection type and a class bound must come first.
- Generic containers are invariant: List<Integer> is not a List<Number>.
- ? extends T fits producers; ? super T fits consumers; ? is used when the element type does not need to be known.
- Generic methods use type parameters when type linkage is needed between parameters and results.
- Comparable<? super T> and Comparator<? super T> help APIs work with natural ordering or a supertype's comparator.
- Wildcard capture helpers allow internal operations with an unknown yet consistent element type.
- Type erasure restricts creating new T, T.class, generic arrays, instanceof parameterized type, and overloading.
- Raw types and unchecked casts should only be isolated at compatibility boundaries, never used as the basis for new APIs.
- Generic varargs can cause heap pollution; @SafeVarargs only exists from Java 7 and must be used under the proper conditions.
- Class<T> is a type token for a concrete class, not fully representing nested parameterized types.
- Generic signatures do not by themselves describe nullability, mutability, thread safety, transactions, or authorization.
- Good generic APIs have few type parameters, just-enough bounds, correctly oriented wildcards, and Javadoc clearly describing the contract.
- Testing a generic API requires checking both runtime behavior and cases the compiler must reject.

### Standard Reference Documentation

- [Java Language Specification — Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html)
- [Java Language Specification — Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html)
- [Java SE API — Collection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html)
- [Java SE API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Java SE API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html)
- [Java SE API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
- [Java SE API — Class](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Java SE API — Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html)
