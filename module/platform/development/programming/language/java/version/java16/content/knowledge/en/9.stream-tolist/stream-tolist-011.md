# Using Type Witnesses and `map()` to Express the Exact Output Type

`Stream.toList()` returns `List<T>` matching the element type `T` of the stream on which the method is called. `toList()` itself has no generic type parameter to tell the compiler to change `T` to a supertype or another result type. When you want the output list to have a specific type, shape the stream's type before the terminal operation.

`map()` is a generic intermediate operation that can produce `Stream<R>`. Type witness syntax such as `.<Animal>map(...)` lets you specify `R` explicitly at the call site. This is useful when you want to widen the element type from a subtype to a supertype, or when you want to clearly express the DTO/interface type produced by a mapper.

## 1. `map()` can change the stream's element type

General signature of `map()`:

```java
<R> Stream<R> map(Function<? super T, ? extends R> mapper)
```

Where:

- `T` is the element type of the source stream.
- `R` is the element type of the stream after mapping.
- `Function` takes a value compatible with `T` and returns a value compatible with `R`.

For example, the source stream is `Stream<String>`, while the mapped result is `Stream<Integer>`:

```java
import java.util.List;

List<String> words = List.of("Java", "Stream", "API");

List<Integer> lengths = words.stream()
    .map(String::length)
    .toList();

System.out.println(lengths); // [4, 6, 3]
```

Here the compiler infers `R` as `Integer` from the value returned by the mapper. `toList()` receives `Stream<Integer>`, so the result is `List<Integer>`.

## 2. Type witness syntax on a `map()` call

A type witness is a way to write a generic method's type argument explicitly. For `map()`, place the type argument after the dot and before the method name:

```java
stream.<Animal>map(mapper)
```

Do not write the type argument after the method name like `stream.map<Animal>(...)`. Also do not write `stream.<Animal>toList()`, because `toList()` is not an independent generic method; it returns `List<T>` based on the stream's existing `T`.

The following examples reuse the type model:

```java
class Animal {}
class Dog extends Animal {}
class Cat extends Animal {}
```

When a stream has type `Stream<Dog>`, we can specify `R` of `map()` as `Animal`:

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog(), new Dog());

List<Animal> animals = dogs.stream()
    .<Animal>map(dog -> dog)
    .toList();
```

Step-by-step type analysis:

1. `dogs.stream()` creates `Stream<Dog>`, so `T` of `map()` is `Dog`.
2. `.<Animal>map(...)` specifies `R` as `Animal`.
3. The lambda receives `Dog` and returns that same object. `Dog` is assignable to `Animal`, so the mapper satisfies result type `R`.
4. The pipeline after `map()` has type `Stream<Animal>`.
5. `toList()` returns `List<Animal>`.

## 3. A type witness is not a cast and creates no new objects

Both approaches below can express a `Stream<Animal>` from a `Stream<Dog>` source:

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog(), new Dog());

List<Animal> byTypeWitness = dogs.stream()
    .<Animal>map(dog -> dog)
    .toList();

List<Animal> byWideningCast = dogs.stream()
    .map(dog -> (Animal) dog)
    .toList();
```

The difference lies in how intent is expressed:

- `.<Animal>map(...)` specifies the result type parameter `R` of the generic method `map()`.
- `(Animal) dog` is an explicit reference cast inside the lambda. This is a safe widening conversion because a `Dog` is always an `Animal`.

A type witness does not convert a `Dog` object into a different `Animal` object, does not invoke a constructor, and performs no runtime type check. It instructs the compiler to type-check the mapper against the chosen result type. When the lambda returns `dog`, the elements in the stream remain the original `Dog` objects; only the static type exposed by the pipeline is `Animal`.

If you need to create new objects, write object-creation logic inside the mapper. The type witness only determines type `R`, while whether objects are created or kept is decided by the lambda.

## 4. The result type can be an interface or supertype

Type witnesses are not limited to parent classes. They are also helpful when you want to expose results through an interface implemented by the source elements:

```java
import java.util.List;

interface Named {
    String name();
}

record User(String name) implements Named {}

List<User> users = List.of(new User("An"), new User("Bình"));

List<Named> namedUsers = users.stream()
    .<Named>map(user -> user)
    .toList();
```

The objects in the list are still `User` instances, yet consumers of the result only depend on the `Named` contract. This reduces coupling to a concrete implementation and makes the API more flexible.

## 5. Using a type witness when the mapper creates a DTO or another result type

Type `R` does not have to be a supertype of `T`. `map()` can transform source elements into an unrelated type in the inheritance hierarchy, as long as the mapper returns a value compatible with `R`.

```java
import java.util.List;

record DogProfile(String name, int age) {}
record DogSummary(String label) {}

List<DogProfile> dogs = List.of(
    new DogProfile("Milo", 3),
    new DogProfile("Luna", 5)
);

List<DogSummary> summaries = dogs.stream()
    .<DogSummary>map(dog -> new DogSummary(
        dog.name() + " (" + dog.age() + " years old)"
    ))
    .toList();

System.out.println(summaries);
// [DogSummary[label=Milo (3 years old)], DogSummary[label=Luna (5 years old)]]
```

In this example, `T` is `DogProfile` and `R` is `DogSummary`. The lambda constructs a new `DogSummary` for each element. The type witness makes clear the stream type after mapping and the list type that `toList()` will return.

If the mapper's return type is already clear enough for the compiler to infer accurately, adding a type witness is not mandatory. Use it when you want to pin or clarify `R`, especially in long generic pipelines or when the result type must match an API contract.

## 6. You can also specify the type when creating the stream

If you are creating a stream from elements of multiple subtypes, you can specify the type argument directly on the factory method:

```java
import java.util.List;
import java.util.stream.Stream;

Animal dog = new Dog();
Animal cat = new Cat();

List<Animal> animals = Stream.<Animal>of(dog, cat).toList();
```

Here the `.<Animal>` type witness applies to `Stream.of(...)`, giving the stream the type `Stream<Animal>` right from the start. This is suitable when elements are gathered directly into a stream with a common type. If the stream already exists with type `Stream<Dog>`, use `.<Animal>map(...)` to widen the element type before collecting.

## 7. `map()` must return a value compatible with the specified type

A type witness does not bypass type checking. If you specify an `R` that is narrower than what the mapper returns, the program still fails to compile.

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog());

List<Dog> sameType = dogs.stream()
    .<Dog>map(dog -> dog)
    .toList(); // Valid

List<Dog> invalid = dogs.stream()
    .<Dog>map(dog -> new Animal())
    .toList(); // Compile error: Animal is not a Dog
```

In the failing example, the mapper is required to return `Dog`, yet creates an arbitrary `Animal`. The compiler rejects this because an `Animal` might be a `Cat` and is not guaranteed to be a `Dog`.

Conversely, if `R` is chosen as `Animal`, the mapper can return `Dog`, `Cat`, or an object of another subtype:

```java
List<Animal> animals = dogs.stream()
    .<Animal>map(dog -> dog)
    .toList();
```

## 8. Distinguishing element type, collection type, and mutability

A type witness controls the element type of the stream after `map()`. It does not change other properties of the collection:

- `Stream<Dog>` after `.<Animal>map(...)` becomes `Stream<Animal>` statically.
- `toList()` on that stream returns `List<Animal>`.
- The list remains unmodifiable per the `Stream.toList()` contract.
- A type witness neither makes the list mutable nor makes element objects immutable.

If the recipient needs a mutable list, you can collect after shaping the output type:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Dog> dogs = List.of(new Dog(), new Dog());

List<Animal> animals = dogs.stream()
    .<Animal>map(dog -> dog)
    .collect(Collectors.toCollection(ArrayList::new));

animals.add(new Cat()); // Valid
```

Here `map()` determines the element type `Animal`; `toCollection(ArrayList::new)` determines the mutable collection type.

## 9. When should you use a type witness?

| Situation | How to write | Reason |
| --- | --- | --- |
| Want to keep the original element type | `stream.map(mapper).toList()` | Let the compiler infer from the mapper. |
| Want to expose a subtype as a supertype | `dogStream.<Animal>map(dog -> dog).toList()` | Explicitly specifies the output element type. |
| Want to expose via an interface | `userStream.<Named>map(user -> user).toList()` | Reduces coupling to concrete implementations. |
| Want to convert an entity to a DTO | `dogStream.<DogSummary>map(this::toSummary).toList()` | Clearly states the data type after mapping. |
| Creating a stream from multiple subtypes | `Stream.<Animal>of(dog, cat).toList()` | Establishes the common type right at the source. |
| Need a mutable collection | Widen with `map()`, then `collect(toCollection(ArrayList::new))` | Separates the element-type decision from the collection-type decision. |

Do not add type witnesses merely to make code longer. When the compiler already infers the right type and that type conveys the intent clearly, letting the compiler infer is more concise. A type witness adds value when it clarifies the type contract a pipeline must produce.

## 10. Key takeaways

- `Stream.toList()` returns `List<T>` matching the receiver stream's element type; you cannot pass a type argument directly to `toList()`.
- `map()` has a result type parameter `R`, so it can produce `Stream<R>` from `Stream<T>`.
- Write an explicit type witness before the method name: `stream.<Animal>map(...)`.
- The mapper must return a value compatible with `R`; a type witness does not skip type checking.
- Use `.<Supertype>map(value -> value)` to express widening without a cast.
- A type witness creates no new objects and does not alter objects at runtime.
- Element type, list mutability, and object immutability are separate properties.

Use `map()` to shape the data type a pipeline needs to emit, and use a type witness when you want to state the generic result type explicitly for both the compiler and human readers. Then choose `toList()` or another collector according to the collection contract the recipient needs.

## References

- [Stream.map() and Stream.toList() – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [Stream.map() and Stream.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Function – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Function.html)
- [Java Language Specification, §15.12 – Method Invocation Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.12)
- [Java Language Specification, §18 – Type Inference](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-18.html)
