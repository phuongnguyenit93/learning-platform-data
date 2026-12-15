# Generic Inference Limits When Assigning the Result to a Supertype `List`

When a `Stream<Dog>` calls `toList()`, the result type is `List<Dog>`. Java does not automatically convert it to `List<Animal>` merely because the receiving variable has type `List<Animal>`, even though `Dog` extends `Animal`. The reason is that the generic `List<T>` is *invariant* in its type parameter, while `Stream.toList()` returns `List<T>` matching the exact element type `T` of the stream. Here *invariant* describes the subtyping relationship of the generic type; it does not mean the collection is immutable or unmodifiable.

To obtain a `List<Animal>`, widen the stream's element type to `Animal` before calling `toList()`, or use the wildcard `List<? extends Animal>` if you only need to read elements. `collect(Collectors.toList())` can infer a different target type in some assignments because `collect` is a generic method taking `Collector<? super T, A, R>`; this relates to target type inference, not a general rule that any `List<Dog>` can be assigned to `List<Animal>`.

## 1. Why is assigning `List<Dog>` to `List<Animal>` invalid?

Suppose we have a simple type hierarchy:

```java
class Animal {}
class Dog extends Animal {}
class Cat extends Animal {}
```

The following examples reuse these three classes.

A `Dog` is an `Animal`, so a variable of type `Dog` can be assigned to a variable of type `Animal`:

```java
Dog dog = new Dog();
Animal animal = dog; // Valid
```

However, the inheritance relationship between element types does not automatically extend to the generic type:

```java
List<Dog> dogs = List.of(new Dog(), new Dog());
List<Animal> animals = dogs; // Compile error
```

`List<Dog>` is not a subtype of `List<Animal>`. If that assignment were allowed, the following code could insert a `Cat` into a list designed to hold only `Dog`:

```java
import java.util.ArrayList;
import java.util.List;

List<Dog> dogs = new ArrayList<>();
// If List<Dog> were treated as List<Animal>, the next line would break type safety:
// List<Animal> animals = dogs;
// animals.add(new Cat());
```

Therefore, Java keeps generic types such as `List<T>`, `Collection<T>`, and `Optional<T>` invariant. `Dog` extending `Animal` does not mean `List<Dog>` extends `List<Animal>`.

## 2. `Stream.toList()` returns the exact element type of the stream

The signature of `Stream.toList()` is:

```java
default List<T> toList()
```

`T` is the type parameter of `Stream<T>`. The `toList()` method does not declare a new type parameter for the compiler to pick a supertype based on the receiving variable.

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog(), new Dog());
List<Dog> dogResult = dogs.stream().toList(); // Valid

List<Animal> animalResult = dogs.stream().toList();
// Compile error: List<Dog> cannot be converted to List<Animal>
```

The receiver's type is already `Stream<Dog>`, so the return type is `List<Dog>`. The target type `List<Animal>` does not change the stream's type parameter `T`.

`var` also does not widen the element type automatically:

```java
var result = dogs.stream().toList();
// Inferred type is List<Dog>

var collected = dogs.stream().collect(java.util.stream.Collectors.toList());
// Also infers List<Dog> because there is no target type List<Animal> here.
```

`var` takes the static type of the initializer expression. It does not ask the compiler to infer a supertype from a variable declaration with a target type.

## 3. Converting the stream to a supertype before calling `toList()`

The clearest way is to use `map()` to produce a stream whose element type is the desired supertype:

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog(), new Dog());

List<Animal> animals = dogs.stream()
    .<Animal>map(dog -> dog)
    .toList();
```

`map()` is a generic method that can choose the result type `R`. The type witness `.<Animal>` explicitly states that the pipeline after mapping is `Stream<Animal>`. Consequently, `toList()` returns `List<Animal>`.

You can also write a cast inside the lambda to express the same intent:

```java
List<Animal> animals = dogs.stream()
    .map(dog -> (Animal) dog)
    .toList();
```

This cast is a safe widening reference conversion because every `Dog` is an `Animal`. Using a type witness is often easier to read when the goal is controlling the generic type of `map()`.

If you are creating a stream from scratch, you can also specify the element type right at the factory:

```java
Animal first = new Dog();
Animal second = new Cat();

List<Animal> animals = java.util.stream.Stream.<Animal>of(first, second)
    .toList();
```

Here the stream is created directly as `Stream<Animal>`, so the result is `List<Animal>`.

## 4. Using `List<? extends Animal>` when you only need to read

If the goal is to accept a list containing objects of `Animal` or its subtypes, and the method only needs to read elements, an upper-bounded wildcard is the right choice:

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog(), new Dog());
List<? extends Animal> animals = dogs.stream().toList();

Animal first = animals.get(0); // Valid
```

`List<? extends Animal>` can reference a `List<Dog>`, `List<Cat>`, or `List<Animal>`. When reading elements, the safe type known to the compiler is `Animal`.

In return, you cannot add an arbitrary `Dog` or `Cat` through the wildcard variable:

```java
import java.util.List;

List<Dog> dogs = List.of(new Dog(), new Dog());
List<? extends Animal> animals = dogs.stream().toList();

animals.add(new Dog()); // Compile error
animals.add(new Cat()); // Compile error
```

The compiler does not know whether the specific type behind the wildcard is `Dog`, `Cat`, or another subtype. Only `null` is type-compatible as an argument, though a list created by `Stream.toList()` is still unmodifiable and will throw `UnsupportedOperationException` on mutator calls.

Note: a wildcard only restricts which operations the compiler permits through a reference. It does not turn a mutable collection into an unmodifiable one. Actual mutability still depends on the collection object and the API contract that created it.

## 5. Why can `collect(Collectors.toList())` be assigned to `List<Animal>`?

This is a difference in generic signatures between the two terminal operations.

`Stream.collect(Collector)` has the simplified signature:

```java
<R, A> R collect(Collector<? super T, A, R> collector)
```

Meanwhile, `Collectors.toList()` is a generic method:

```java
static <T> Collector<T, ?, List<T>> toList()
```

With `Stream<Dog>`, the `? super T` parameter of `collect` allows the collector to accept `Dog` or a supertype of `Dog`. The result type `R` of `collect` is also a type parameter of the generic method and can be inferred from the assignment's target type.

Thus, the following example is valid:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Dog> dogs = List.of(new Dog(), new Dog());
List<Animal> animals = dogs.stream()
    .collect(Collectors.toList());
```

You can factor out the collector to see the target type more clearly:

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

List<Dog> dogs = List.of(new Dog(), new Dog());

Collector<Animal, ?, List<Animal>> collector = Collectors.toList();
List<Animal> animals = dogs.stream().collect(collector);
```

The collector can accept `Dog` elements because `Dog` is an `Animal`, and accumulate them into a `List<Animal>`. This does not change the invariance of `List<T>`; it is the contravariant input type `? super T` of `Collector` combined with target type inference on the generic `collect` method.

However, do not choose `Collectors.toList()` just to get a mutable list. That collector's contract does not guarantee the implementation type or mutability. If a mutable `ArrayList` is needed, use `Collectors.toCollection(ArrayList::new)` after converting the stream to the desired element type:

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

## 6. Choosing a declaration based on how the result is used

| Need | Declaration or conversion approach | Meaning |
| --- | --- | --- |
| Keep the stream's exact element type | `List<Dog> dogs = dogStream.toList()` | Result is `List<Dog>`. |
| Only read elements as the supertype | `List<? extends Animal> animals = dogStream.toList()` | Can read each element as `Animal`; cannot add arbitrary subtypes. |
| Need exact `List<Animal>` without modification | `dogStream.<Animal>map(dog -> dog).toList()` | Changes the stream's element type before collecting. |
| Need mutable `List<Animal>` | Widen with `map()` then `collect(toCollection(ArrayList::new))` | Explicitly creates `ArrayList<Animal>`. |
| Use a collector and want target type inference | `dogStream.collect(Collectors.toList())` in a `List<Animal>` assignment context | Valid due to `collect`'s generic signature; does not guarantee mutability. |

Do not use unchecked casts to bypass generic errors:

```java
// Do not use raw/unchecked casts to turn List<Dog> into List<Animal>:
// List<Animal> animals = (List<Animal>) (List<?>) dogStream.toList();
```

This cast bypasses the compiler's type-safety checks. It does not convert elements or produce a collection of the truly compatible type; later, add and read operations can fail or violate the list's contract.

## 7. Designing methods that accept lists from multiple subtypes

If a method only reads objects belonging to a hierarchy, declare the parameter with `? extends` so it can accept multiple list types:

```java
import java.util.List;

class AnimalPrinter {
    static void printNames(List<? extends Animal> animals) {
        for (Animal animal : animals) {
            System.out.println(animal);
        }
    }
}
```

The method can accept `List<Dog>`, `List<Cat>`, or `List<Animal>`. If the method must add an arbitrary `Animal` to the list, a `List<Animal>` parameter is a different contract and callers must provide that exact type.

A common rule of thumb is PECS: *Producer Extends, Consumer Super*. When only reading values provided by a collection, `? extends Animal` fits. When writing `Animal` values into an input generic structure, `? super Animal` is usually more appropriate. This is a general wildcard design rule; it does not alter the fixed `List<T>` return type of `Stream.toList()`.

## 8. Key takeaways

- `Dog` is a subtype of `Animal`, but `List<Dog>` is not a subtype of `List<Animal>`.
- `Stream<Dog>.toList()` returns `List<Dog>` because `toList()` returns `List<T>` matching the receiver's element type.
- The target type of the receiving variable cannot automatically change the `T` already fixed in `Stream<T>`.
- Use `.<Animal>map(...)` or map each element to `Animal` before `toList()` when `List<Animal>` is required.
- Use `List<? extends Animal>` if you only need to read multiple subtype lists through a shared API.
- `collect(Collectors.toList())` can infer the result type from the target type thanks to `collect`'s generic signature; that does not guarantee a mutable collection.
- Do not use raw types or unchecked casts to bypass generic checks.

Distinguish between the element type in a stream, the generic type of a collection, and the target type of an assignment. When a list containing a supertype is needed, the clearest and most stable approach is converting the stream's element type before collecting; use wildcards when the API only needs to read subtypes.

## References

- [Stream – Java SE 26 API (`toList()` and `collect()`)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Stream – Java SE 16 API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html)
- [Collectors.toList() – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toList())
- [Java Language Specification, §4.10 – Subtyping](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.10)
- [Java Language Specification, §18.5 – Type Inference](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-18.html#jls-18.5)
- [Type Inference – Dev.java](https://dev.java/learn/language/fp/generics/type-inference/)
