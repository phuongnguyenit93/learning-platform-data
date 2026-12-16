# Generics, Wildcards, and the PECS Rule When Accepting or Returning Functions

When working with **higher-order functions in Java**, we often want to pass existing behavior into a generic method: applying a function across a list of elements, testing a predicate, transforming results, or returning a newly configured function. However, such methods become hard to reuse if they only accept an exact type like **Function<Dog, String>** when the caller already has a **Function<Animal, String>** capable of handling every Dog.

**Generics**, **wildcards**, and the **PECS rule (Producer Extends, Consumer Super)** solve this with **static type safety**. What makes this interesting is that **Function<T,R> is simultaneously a consumer of T and a producer of R**. Therefore, when *accepting a function as a parameter*, the signature is usually **Function<? super T, ? extends R>**, rather than naively putting `extends` in both positions.

This lesson belongs to the **Java Data Modeling** chapter in the **FUNCTIONAL_PROGRAMMING** module. We study how to design APIs supporting pure functions, immutable data, and function composition while understanding the trade-off between API flexibility and type clarity. Examples target Java 8+ unless noted otherwise; no external functional programming framework is required.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Java generic invariance** and why **Function<Animal,String>** cannot be directly assigned to **Function<Dog,String>**.
2. Apply PECS when a structure **supplies data**, when a structure **accepts data**, and when a **Function takes T and returns R**.
3. Properly design parameters using **Function<? super T,? extends R>**, **Predicate<? super T>**, **Consumer<? super T>**, or **Supplier<? extends T>**.
4. Distinguish **wildcards on function parameters** from **the return type of a function-producing method**; know when returning an exact **Function<T,R>** is better.
5. Read the real signatures of **Stream.map**, **Optional.map**, **Function.compose**, **Function.andThen**, and **Comparator.comparing**.
6. Analyze type inference, wildcard capture limitations, type erasure, and side effects inside lambdas.
7. Test and refine generic APIs for high reusability without unsafe casts.

## 1. Foundation: Java Generics Are Invariant

Suppose **Dog extends Animal**, and every Dog is an Animal:

~~~java
class Animal {
    private final String name;

    Animal(String name) {
        this.name = name;
    }

    String getName() {
        return name;
    }
}

class Dog extends Animal {
    Dog(String name) {
        super(name);
    }
}
~~~

At the ordinary type level:

~~~java
Animal pet = new Dog("Milo"); // Valid: Dog is an Animal.
~~~

However, Java generics are **not automatically covariant**:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Dog> dogs = new ArrayList<>();

// DOES NOT COMPILE:
// List<Animal> animals = dogs;
~~~

If that assignment were allowed, a caller could add a non-Dog Animal into the same list, breaking the **List<Dog>** promise. Hence, by default, **List<Dog> is not a List<Animal>**.

The same rule applies to `Function`:

~~~java
import java.util.function.Function;

Function<Animal, String> animalName =
    animal -> animal.getName();

// DOES NOT COMPILE:
// Function<Dog, String> dogName = animalName;
~~~

This seems counterintuitive: **animalName can process a Dog**, yet Java still forbids direct assignment because the two parameterized types are distinct and **Function<T,R> declares no variance at the type-parameter level**.

**Use-site variance with wildcards** lets us express the needed flexibility without breaking type safety:

~~~java
Function<? super Dog, ? extends CharSequence> nameOfDog =
    animalName;

CharSequence name = nameOfDog.apply(new Dog("Milo"));
System.out.println(name); // Milo
~~~

Read each part:

- **? super Dog**: the function can **accept Dog**, or accept a supertype of Dog (such as Animal, Object).
- **? extends CharSequence**: the result is a subtype of CharSequence (such as String), so callers can read it as CharSequence.

In this example, `Function<Animal,String>` satisfies both sides.

## 2. PECS Basics: Producer Extends, Consumer Super

The PECS rule comes from **the direction data flows through an API**:

- **Producer** supplies values that we read as `T` → use **? extends T**.
- **Consumer** accepts `T` values that we pass into it → use **? super T**.

Here, "producer" and "consumer" **describe the role relative to the method being written**, not a class name. The same structure can play different roles in different methods.

### 2.1. Data Source: `extends`

~~~java
import java.util.List;

static void printAnimalNames(List<? extends Animal> source) {
    for (Animal animal : source) {
        System.out.println(animal.getName());
    }
}

List<Dog> dogs = java.util.Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

printAnimalNames(dogs);
~~~

**List<? extends Animal>** can reference a `List<Animal>`, `List<Dog>`, or a list of any other `Animal` subtype. Reading elements out as `Animal` is safe.

Yet we cannot add an arbitrary `Animal`:

~~~java
static void notAllowed(List<? extends Animal> source) {
    // DOES NOT COMPILE:
    // source.add(new Animal("Other"));
}
~~~

Because `source` might actually point to a `List<Dog>`, adding a non-Dog `Animal` would be unsafe. Java permits adding `null` in suitable `List` types, but that is not a useful data-population mechanism and does not change the producer semantics.

### 2.2. Data Sink: `super`

~~~java
import java.util.List;

static void appendDog(List<? super Dog> target, Dog dog) {
    target.add(dog);
}

List<Animal> animals = new java.util.ArrayList<>();
appendDog(animals, new Dog("Milo"));
~~~

**List<? super Dog>** can be a `List<Dog>`, `List<Animal>`, or `List<Object>`. All of them can **accept a Dog**.

When reading elements out of such a list, Java only guarantees **`Object`**:

~~~java
static Object firstOrNull(List<? super Dog> target) {
    return target.isEmpty() ? null : target.get(0);
}
~~~

Because the list could actually be a `List<Object>` holding mixed element types, Java cannot guarantee a retrieved element is a `Dog`.

### 2.3. PECS Summary Table

| Role Relative to the API | Pattern | Guarantee |
| --- | --- | --- |
| Need to read `A` from structure | `List<? extends A>` | Read elements as `A` |
| Need to write `A` into structure | `List<? super A>` | Can add `A` or its subtypes |
| Need both exact reading and writing of `A` | `List<A>` | Exact element type known |
| Do not care about element type | `List<?>` | Safely read as `Object`; cannot add arbitrarily |

PECS **is not a mandate to "put wildcards on every generic."** If an API needs to read and write the exact same type, an explicit type parameter `A` is usually more appropriate.

## 3. `Function` Has Two Directions: Consumes `T`, Produces `R`

Look at `Function`'s signature:

~~~java
interface Function<T, R> {
    R apply(T value);
}
~~~

Here **`T` enters the `Function`**, and **`R` exits the `Function`**:

~~~text
T  ----[ Function<T,R> ]---->  R
^                             ^
|                             |
Function accepts T            Function returns R
(consumer of T)               (producer of R)
~~~

So when our method **accepts a function to invoke**, the two type parameters point in opposite directions:

~~~text
Function<? super T, ? extends R>
          ^             ^
          |             |
   accepts T or         returns R or
   supertype            subtype
~~~

### 3.1. Why `super` on the Input?

Suppose the API calls **`mapper.apply(dog)`**. A `Function` accepting `Animal` works because **Dog is an Animal**:

~~~java
import java.util.function.Function;

Function<Animal, String> displayAnimal =
    a -> a.getName().toUpperCase();

Function<? super Dog, String> displayDog =
    displayAnimal;

String text = displayDog.apply(new Dog("Milo"));
~~~

If we wrote **Function<? extends Dog,String>** instead, the function might actually accept only some unknown narrow subtype of `Dog`. We **cannot guarantee** an arbitrary `Dog` fits that function's input.

### 3.2. Why `extends` on the Output?

Suppose the API needs a **`CharSequence`** result; a function returning `String` is valid:

~~~java
Function<Dog, String> dogLabel =
    dog -> "Dog: " + dog.getName();

Function<Dog, ? extends CharSequence> label =
    dogLabel;

CharSequence result = label.apply(new Dog("Milo"));
~~~

If we used **? super CharSequence** for the result, the `Function` could return `Object`; there is no guarantee an `Object` is a `CharSequence`. Hence **`extends`** is right for the **produced value**.

### 3.3. Combining Both

~~~java
Function<Animal, String> animalName =
    animal -> animal.getName();

Function<? super Dog, ? extends CharSequence> flexible =
    animalName;

CharSequence output = flexible.apply(new Dog("Milo"));
~~~

This is **PECS applied to both type parameters of the same `Function`**. The method invoking the `Function` does not need to know whether it takes `Animal` or `Dog`, nor whether it returns `String` or another `CharSequence` subtype; it only needs to know it **can call it with `Dog`** and **read the result as `CharSequence`**.

## 4. Designing Methods That Accept Functions: From Narrow to Flexible Signatures

Let us build a manual `map` in Java 8 to observe generics:

### 4.1. Overly Narrow Version

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> mapStrict(
        List<T> values,
        Function<T, R> mapper) {
    List<R> result = new ArrayList<>();
    for (T value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

This signature is valid and sufficient for many apps. However, requiring **the exact same `T` and `R` everywhere** reduces flexibility when callers have a list of subtypes and a callback taking a supertype or returning a subtype.

### 4.2. Version Applying PECS

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

static <T, R> List<R> mapFlexible(
        List<? extends T> source,
        Function<? super T, ? extends R> mapper) {
    List<R> result = new ArrayList<>();

    for (T value : source) {
        R transformed = mapper.apply(value);
        result.add(transformed);
    }

    return result;
}
~~~

Trace the data flow:

1. **`source`** is a producer: reading elements as `T` → **`List<? extends T>`**.
2. **`mapper`** accepts `T` or a supertype of `T` → **`Function<? super T,...>`**.
3. **`mapper`** returns a value of `R` or a subtype of `R` → **`Function<...,? extends R>`**.
4. **`result`** is newly constructed with the exact type `List<R>` owned by the method; no wildcard needed.

### 4.3. Call Using Subtypes and Supertypes

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

List<Dog> dogs = Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

Function<Animal, String> getAnimalName =
    animal -> animal.getName();

List<String> names =
    mapFlexible(dogs, getAnimalName);

System.out.println(names); // [Milo, Luna]
~~~

The flexible signature expresses what the domain needs: **a source producing `Dog`s** and **a callback capable of handling `Dog`s**, rather than forcing `Function<Dog,String>` everywhere.

This signature can also produce a wider result type:

~~~java
List<CharSequence> labels =
    mapFlexible(dogs, getAnimalName);
~~~

Since `String` implements `CharSequence`, Java can infer `R` matching the target type `List<CharSequence>`. Inference still depends on the overall generic constraints of the call; avoid unchecked casts when the compiler cannot infer a solution.

### 4.4. Why Not Just Use `Function<Object,Object>`?

~~~java
static List<Object> mapEverything(
        List<Object> values,
        Function<Object, Object> mapper) {
    List<Object> result = new ArrayList<>();
    for (Object value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

This signature **cannot accept `List<Dog>`** as `List<Object>` due to invariance, and throws away result type information. Generics with two parameters `T`/`R` and positional wildcards let the compiler verify that **`R` matches what the caller expects**.

### 4.5. Purity Does Not Come from Wildcards

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

Function<Animal, String> countedName = animal -> {
    counter.incrementAndGet();
    return animal.getName();
};

List<String> names = mapFlexible(dogs, countedName);
~~~

PECS types check out cleanly, yet the callback mutates `counter` and has a **side effect**. Wildcards guarantee **type relationships**, not callback purity, parallel safety, immutability, or exception freedom.

## 5. Other Functional Interfaces Seen Through PECS

Not every callback has two type parameters like `Function<T,R>`. To pick wildcards, inspect the **SAM (single abstract method)** and ask: **do values enter the callback or exit the callback?**

### 5.1. `Consumer`: Accepts `T` Only, So Use `super`

**`Consumer<T>`** has SAM:

~~~java
void accept(T value);
~~~

If an API takes a `Consumer` to feed `Dog` into it, a callback **accepting `Animal`** is valid:

~~~java
import java.util.function.Consumer;

static void announceDog(
        Dog dog,
        Consumer<? super Dog> announce) {
    announce.accept(dog);
}

Consumer<Animal> printAnimal =
    animal -> System.out.println(animal.getName());

announceDog(new Dog("Milo"), printAnimal);
~~~

`announceDog` **supplies `Dog` to the callback**; from the **`Consumer`'s perspective**, it **consumes `Dog`**, so **`? super Dog`** is needed.

This example shows that "producer" or "consumer" depends on **the role at the specific parameter position**. The outer method supplies the data, while the callback parameter type describes the `Consumer`'s **input capability**.

### 5.2. `Supplier`: Supplies `T` Only, So Use `extends`

**`Supplier<T>`** has SAM:

~~~java
T get();
~~~

A `Supplier` creating `Dog` works wherever an `Animal` is needed:

~~~java
import java.util.function.Supplier;

static Animal obtainAnimal(Supplier<? extends Animal> source) {
    return source.get();
}

Supplier<Dog> createDog = () -> new Dog("Milo");
Animal animal = obtainAnimal(createDog);
~~~

`Supplier` accepts no `Animal` to process; it **outputs** a value of `Animal` or a subtype. Thus **`extends`** fits the **output** position.

### 5.3. `Predicate`: Accepts `T`, So Use `super`

**`Predicate<T>`** accepts `T` and returns `boolean`:

~~~java
boolean test(T value);
~~~

When an API needs to test a `Dog`, a `Predicate` testing **`Animal`** suffices:

~~~java
import java.util.function.Predicate;

static boolean checkDog(
        Dog dog,
        Predicate<? super Dog> test) {
    return test.test(dog);
}

Predicate<Animal> hasName =
    animal -> !animal.getName().isEmpty();

boolean accepted = checkDog(new Dog("Milo"), hasName);
~~~

We do not write **`Predicate<? extends Dog>`** here because the callback might only accept some narrower `Dog` subtype rather than any `Dog`.

### 5.4. `BiFunction`: Both Inputs `super`, Result `extends`

**`BiFunction<A,B,R>`** has SAM:

~~~java
R apply(A a, B b);
~~~

With two inputs passed into the callback, **both consume data**:

~~~java
import java.util.function.BiFunction;

static CharSequence labelDog(
        Dog dog,
        Integer count,
        BiFunction<? super Dog, ? super Integer,
                   ? extends CharSequence> maker) {
    return maker.apply(dog, count);
}

BiFunction<Animal, Number, String> formatter =
    (animal, amount) -> animal.getName() + ": " + amount;

CharSequence text =
    labelDog(new Dog("Milo"), 3, formatter);

System.out.println(text); // Milo: 3
~~~

`formatter` takes `Animal` and `Number` (respective supertypes) and returns `String` (a subtype of `CharSequence`). The rule applies **per type-parameter position**:

~~~text
BiFunction<? super A, ? super B, ? extends R>
                 ^          ^           ^
                 |          |           |
             accepts A  accepts B   returns R
~~~

### 5.5. `Comparator`: Accepts Two `T` Values, So Use `super`

**`Comparator<T>`** compares two `T`s:

~~~java
int compare(T left, T right);
~~~

To sort `Dog`s, `Comparator<Animal>` can compare any two `Dog`s:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Dog> dogs = new java.util.ArrayList<>(Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
));

Comparator<Animal> byName =
    (left, right) ->
        left.getName().compareTo(right.getName());

dogs.sort(byName);
~~~

The signature **`List.sort(Comparator<? super E>)`** enables this. It follows the same principle as `Consumer`: a comparator **accepts `E` values to compare**, rather than producing `E`.

### 5.6. Functional Interface Summary Table

| Callback | Primary Method | Flexible Parameter Type When API Feeds `T` In or Reads `R` Out |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T)` | `Function<? super T, ? extends R>` |
| `Consumer<T>` | `void accept(T)` | `Consumer<? super T>` |
| `Predicate<T>` | `boolean test(T)` | `Predicate<? super T>` |
| `Supplier<R>` | `R get()` | `Supplier<? extends R>` |
| `BiFunction<A,B,R>` | `R apply(A,B)` | `BiFunction<? super A, ? super B, ? extends R>` |
| `Comparator<T>` | `int compare(T,T)` | `Comparator<? super T>` |

Do not mechanically put all these wildcards in **every variable declaration**. They shine at **API boundaries** receiving caller-supplied callbacks, where accepting compatible `Function`/`Consumer`/`Supplier` types matters.

## 6. When a Method Returns a Function: Consider Exact Types

PECS is very useful when **accepting a caller-supplied function**. However, when **a method builds and returns a `Function`** for callers to use onward, wildcards in the return type can make the API harder to compose and understand.

### 6.1. Factory Returning a Concrete `Function`

~~~java
import java.util.function.Function;

static Function<Dog, String> dogLabeler(String prefix) {
    return dog -> prefix + dog.getName();
}

Function<Dog, String> label = dogLabeler("Dog: ");
System.out.println(label.apply(new Dog("Milo")));
// Dog: Milo
~~~

The return type is exact **`Function<Dog,String>`**: callers know they pass `Dog` and receive `String`. There is no reason to add wildcards when the factory's contract is exact.

### 6.2. Generic Factory Taking a Flexible `Function` and Returning an Exact `Function`

~~~java
import java.util.function.Function;

static <T> Function<T, String> createLabeler(
        String prefix,
        Function<? super T, ? extends CharSequence> stringify) {
    return value -> prefix + stringify.apply(value);
}

Function<Animal, String> animalName =
    animal -> animal.getName();

Function<Dog, String> dogLabel =
    createLabeler("Pet: ", animalName);

System.out.println(dogLabel.apply(new Dog("Luna")));
// Pet: Luna
~~~

Because `createLabeler` **consumes a caller-supplied `Function`**, its parameter uses PECS. Yet the factory itself **guarantees** the returned `Function` takes `T` and returns `String`, making **`Function<T,String>`** a clean, exact contract.

### 6.3. When Forwarding a `Function`

~~~java
import java.util.function.Function;

static <T, R> Function<T, R> adapt(
        Function<? super T, ? extends R> mapper) {
    return value -> mapper.apply(value);
}

Function<Animal, String> animalName =
    animal -> animal.getName();

Function<Dog, CharSequence> dogName =
    adapt(animalName);
~~~

`adapt` builds an adapter taking exact `T` and returning `R` (potentially wider than the original return type). This gives callers a clean **`Function<T,R>`** without carrying wildcard captures into downstream API calls.

An adapter does not change the original callback's purity, clone data, or memoize results. Every call to the adapted `Function` still invokes the original callback.

### 6.4. Returning Wildcard Types Directly Can Be Awkward to Use

~~~java
import java.util.function.Function;

static Function<? super Dog, ? extends CharSequence> looseDogName() {
    Function<Animal, String> name =
        animal -> animal.getName();
    return name;
}

Function<? super Dog, ? extends CharSequence> loose =
    looseDogName();

CharSequence name = loose.apply(new Dog("Milo")); // Valid.

// DOES NOT COMPILE: Java does not assign a Function with
// two wildcard captures to an exact Function<Dog, CharSequence>.
// Function<Dog, CharSequence> exact = looseDogName();
~~~

A wildcard return type **is not wrong**: callers can still invoke `apply(Dog)` and get `CharSequence`. Yet it advertises a **less specific** contract about the actual `Function` type, making it harder to pass to APIs expecting exact `Function<Dog,CharSequence>`.

**Design recommendation:** prefer **clear, stable return types**, such as `Function<T,R>`, when the method genuinely provides that contract. Use wildcards in return types only to enforce an intentional invariant or restriction, not from a misconception that PECS belongs everywhere.

### 6.5. Generic Return Types Do Not Always Need `Function`

If callers only want a **transformed value**, return `R` instead of returning a `Function`:

~~~java
import java.util.function.Function;

static <T, R> R convert(
        T value,
        Function<? super T, ? extends R> converter) {
    return converter.apply(value);
}

String text = convert(new Dog("Milo"),
    (Animal a) -> a.getName());
~~~

If callers need a **reusable pipeline**, return a `Function`. If they only need the value, returning `R` is simpler and exposes fewer implementation details.

## 7. Composing `Function`s with Type-Safe Generic Signatures

Composition clearly demonstrates **input/output direction** because the first `Function` **produces** the value that the second `Function` **consumes**.

### 7.1. `andThen` and `compose` in the Java Standard Library

On `Function<T,R>`:

~~~java
<V> Function<T, V> andThen(
        Function<? super R, ? extends V> after);

<V> Function<V, R> compose(
        Function<? super V, ? extends T> before);
~~~

Read via PECS:

- **`andThen(after)`**: the current `Function` returns `R`, so `after` must **accept `R`** → **`? super R`**. `after`'s result is read as `V` → **`? extends V`**.
- **`compose(before)`**: `before` takes `V` first → **`? super V`**; `before` must **return something usable as `T`** → **`? extends T`**.

~~~text
Function<T,R>.andThen(Function<? super R,? extends V>)

T ---> R ---> V

Function<T,R>.compose(Function<? super V,? extends T>)

V ---> T ---> R
~~~

### 7.2. Example Using a Supertype in the Next Step

~~~java
import java.util.function.Function;

Function<Dog, String> readName =
    Dog::getName;

Function<CharSequence, Integer> countChars =
    chars -> chars.length();

Function<Dog, Integer> nameLength =
    readName.andThen(countChars);

System.out.println(nameLength.apply(new Dog("Milo"))); // 4
~~~

The `String` output of `readName` is a `CharSequence`; the next `Function` **accepts `CharSequence`** and therefore handles `String`.

### 7.3. Example Using a Supertype in the Previous Step

~~~java
Function<Dog, String> readName = Dog::getName;
Function<Animal, Dog> toDog = animal -> new Dog(animal.getName());

Function<Animal, String> nameFromAnimal =
    readName.compose(toDog);

System.out.println(
    nameFromAnimal.apply(new Animal("Luna"))
); // Luna
~~~

Here `toDog` takes `Animal` and returns `Dog`, matching the `Dog` input `readName` expects. No cast from `Function<Animal,Dog>` to `Function<Animal,Animal>` is needed.

### 7.4. Writing a Generic Composition Helper

~~~java
import java.util.function.Function;

static <A, B, C> Function<A, C> chain(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second) {
    return value -> second.apply(first.apply(value));
}

Function<Animal, String> getName = Animal::getName;
Function<CharSequence, Integer> count = CharSequence::length;

Function<Dog, Integer> dogNameLength =
    chain(getName, count);
~~~

`chain`'s signature accepts **two flexible callbacks**, and returns a `Function` **taking exact `A` and returning `C`**. This is a useful pattern when building a pure data-transformation library.

However, do not rewrite `Function.andThen` in projects when standard APIs already fit. `chain` here **illustrates the PECS mechanics**, rather than recommending redundant wrappers.

## 8. PECS Simultaneously for Source, Sink, and Mapper

A real task often accepts not only a callback, but also a **data source** and a **destination collection**.

~~~java
import java.util.Collection;
import java.util.function.Function;

static <A, B> void transferMapped(
        Iterable<? extends A> source,
        Collection<? super B> destination,
        Function<? super A, ? extends B> mapper) {
    for (A item : source) {
        destination.add(mapper.apply(item));
    }
}
~~~

Following value flow:

~~~text
Iterable<? extends A>
       |
       | produces A
       v
Function<? super A, ? extends B>
       |
       | produces B
       v
Collection<? super B>
       |
       | accepts B
       v
   Stores result
~~~

### 8.1. Calling with `Dog`, `Animal`, and `Object`

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.function.Function;

List<Dog> dogs = Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

Function<Animal, String> getName = Animal::getName;
Collection<Object> output = new ArrayList<>();

transferMapped(dogs, output, getName);

System.out.println(output); // [Milo, Luna]
~~~

Types do not need exact equality:

- **`List<Dog>`** supplies `A = Dog` (or a compatible `A`).
- **`Function<Animal,String>`** accepts `Dog` and returns `String`.
- **`Collection<Object>`** accepts `String` because `String` is an `Object`.

### 8.2. Why Not Use `Collection<? extends B>` as the Destination?

~~~java
static <B> void cannotAppend(
        Collection<? extends B> destination,
        B value) {
    // DOES NOT COMPILE:
    // destination.add(value);
}
~~~

`destination` is where **`B` is consumed**. With `extends`, Java does not know the concrete subtype stored inside, so it forbids adding an arbitrary `B`.

### 8.3. Why Not Use `Iterable<? super A>` as the Source?

~~~java
static <A> void cannotReadAsA(
        Iterable<? super A> source) {
    for (Object item : source) {
        // Only guaranteed to read Object.
    }
}
~~~

With **`? super A`**, elements may be `Object`s of many kinds. To read elements safely as `A`, **`? extends A`** is the natural choice.

### 8.4. Read/Write Direction Does Not Change When Using Lambdas

Switching a mapper from a lambda to a method reference does not change data flow direction:

~~~java
Collection<Object> result = new ArrayList<>();
transferMapped(dogs, result, Animal::getName);
~~~

What matters is **the callback's input/output signature**, not whether the callback is written as a lambda, method reference, or anonymous class.

## 9. Reading PECS Signatures in the Standard Java API

The rules just established are not a special trick for custom methods. Java's standard library uses them across core functional methods.

### 9.1. `Stream.map`

On **`Stream<T>`**, `map`'s signature is:

~~~java
<R> Stream<R> map(
        Function<? super T, ? extends R> mapper);
~~~

Read aloud: `Stream` supplies element `T` to `mapper`; `mapper` may **accept `T` or a supertype of `T`**, and may **return `R` or a subtype of `R`**.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Dog> dogs = Arrays.asList(new Dog("Milo"), new Dog("Luna"));
Function<Animal, String> animalName = Animal::getName;

List<String> names = dogs.stream()
    .map(animalName)
    .collect(Collectors.toList());

System.out.println(names); // [Milo, Luna]
~~~

If `map` accepted only **`Function<Dog,String>`**, a `Function<Animal,String>` like `animalName` would be hard to reuse. PECS wildcards in library APIs solve this.

### 9.2. `Optional.map`

On **`Optional<T>`**, Java defines:

~~~java
<U> Optional<U> map(
        Function<? super T, ? extends U> mapper);
~~~

~~~java
import java.util.Optional;
import java.util.function.Function;

Optional<Dog> maybeDog =
    Optional.of(new Dog("Milo"));

Function<Animal, String> animalName =
    Animal::getName;

Optional<String> name = maybeDog.map(animalName);
System.out.println(name); // Optional[Milo]
~~~

`Optional.map` invokes `mapper` only when a value is present. By `Optional`'s contract, if `mapper` returns `null`, the result is `Optional.empty()`. Yet **`Optional.map` does not catch exceptions**; runtime errors thrown by `mapper` propagate.

### 9.3. `Stream.flatMap`: Multi-Level Generics

On `Stream<T>`, the signature is:

~~~java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper);
~~~

There are two producer levels:

1. **`Function`** accepts `T` → **`? super T`**.
2. **`Function`** returns a `Stream` producing values of subtype `R` → **`? extends Stream<? extends R>`**.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<Dog> dogs = Arrays.asList(
    new Dog("Milo"),
    new Dog("Luna")
);

List<CharSequence> names = dogs.stream()
    .flatMap(dog -> Stream.of(dog.getName()))
    .collect(Collectors.toList());

System.out.println(names); // [Milo, Luna]
~~~

Each `Dog` produces a `Stream<String>`; `String` is a subtype of `CharSequence`, so they flatten into `Stream<CharSequence>` under the target type context.

**Do not confuse wildcards with `flatMap`:** wildcards make signatures **safely accept wider related types**, whereas `flatMap` **flattens one layer of `Stream` structure**. Those are two independent concepts.

### 9.4. `Comparator.comparing`

One overload of `Comparator.comparing` has the signature:

~~~java
static <T, U extends Comparable<? super U>>
Comparator<T> comparing(
    Function<? super T, ? extends U> keyExtractor);
~~~

Here:

- **`keyExtractor`** accepts `T`, returns `U` → uses **`Function<? super T,? extends U>`**.
- The bound **`U extends Comparable<? super U>`** lets key type `U` be compared against other `U` values, even if `Comparable` is defined on a suitable supertype.

~~~java
import java.util.Comparator;

Comparator<Dog> dogsByName =
    Comparator.comparing(Animal::getName);
~~~

With `Animal::getName`, the compiler applies a method reference accepting `Animal` to extract a `String` key from `Dog`.

### 9.5. `Function.compose` and `andThen`

These signatures are also textbook PECS examples:

~~~java
// Inside Function<T, R>:
<V> Function<V, R> compose(
    Function<? super V, ? extends T> before);

<V> Function<T, V> andThen(
    Function<? super R, ? extends V> after);
~~~

**`compose`**: `before` must **produce `T`**, so `before`'s output is **`? extends T`**. **`andThen`**: `after` must **accept `R`**, so `after`'s input is **`? super R`**.

This ties PECS directly to **composition order**:

~~~text
before : V -> T
current: T -> R
after  : R -> X

current.compose(before)   : V -> R
current.andThen(after)    : T -> X
~~~

### 9.6. `Predicate.and` and `Consumer.andThen`

Same-type combinators also use wildcards:

~~~java
// Inside Predicate<T>:
Predicate<T> and(Predicate<? super T> other);

// Inside Consumer<T>:
Consumer<T> andThen(Consumer<? super T> after);
~~~

For `Predicate`, `and` evaluates the first predicate and **short-circuits** if `false`. For `Consumer`, `andThen` runs two actions sequentially on **the same `T` value**, passing no result from the first to the second because `Consumer` returns `void`.

PECS only enables **type compatibility** of the second callback; evaluation order and semantics still belong to each method's contract.

## 10. Type Inference, Wildcard Capture, and Limits

### 10.1. Java Does Not Support Declaration-Site Variance on `Function`

In some languages with declaration-site generic variance, an input parameter can be marked **contravariant** and an output parameter **covariant** right inside the function type declaration. Java expresses this need via **use-site wildcards**.

~~~java
Function<Animal, String> animalName = Animal::getName;

// DOES NOT COMPILE due to generic invariance:
// Function<Dog, CharSequence> direct = animalName;

// Valid via wildcards:
Function<? super Dog, ? extends CharSequence> flexible =
    animalName;
~~~

Do not confuse **generic type assignment** with **function invocation**. Calling `Function<Animal,String>` with a `Dog` is valid; why it cannot assign directly to `Function<Dog,CharSequence>` is a rule about **generic reference types**.

### 10.2. A Wildcard Is Not a Named Type Parameter

**`? extends T`** means there is some unknown concrete type at or below `T`; **`? super T`** means there is some unknown concrete type at or above `T`. Question marks **do not promise that two separate positions share the same type**.

~~~java
import java.util.List;

static void cannotMove(List<?> source, List<?> target) {
    // Cannot guarantee compatible element types:
    // target.add(source.get(0)); // DOES NOT COMPILE.
}
~~~

When a method must guarantee **the same type `T` is read in one place and written in another**, use a named type parameter:

~~~java
import java.util.List;

static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> target) {
    if (!source.isEmpty()) {
        target.add(source.get(0));
    }
}
~~~

Here **`T`** links source and target; `extends`/`super` specify data transfer direction. Standalone wildcards cannot replace named type variables in linking positions.

### 10.3. Wildcard Capture and Generic Helpers

Sometimes Java cannot directly write an element back from `List<?>` into the same list, even though logically sound. A generic helper can **name the captured type**:

~~~java
import java.util.List;

static void replaceFirstWithItself(List<?> values) {
    replaceCaptured(values);
}

private static <T> void replaceCaptured(List<T> values) {
    if (!values.isEmpty()) {
        T first = values.get(0);
        values.set(0, first);
    }
}
~~~

Because **`T`** represents a fixed element type inside the helper, `get` and `set` align cleanly. This is **wildcard capture conversion**, not runtime casting or a type-safety bypass.

Note that this helper merely illustrates the mechanism: setting the first element back to itself has no business value. In real code, use wildcard capture only when API signatures genuinely require it.

### 10.4. Overly Complex Wildcards Can Obscure Inference

The more nested layers a signature has, the more constraints the compiler must solve:

~~~java
static <A, B, C> java.util.function.Function<A, C> chain(
        java.util.function.Function<? super A, ? extends B> f,
        java.util.function.Function<? super B, ? extends C> g) {
    return a -> g.apply(f.apply(a));
}
~~~

If a call fails to infer types as expected, try:

1. **Declaring typed intermediate variables**, e.g., `Function<Animal,String>`.
2. **Specifying a target type** for the receiving variable, e.g., `Function<Dog,Integer>`.
3. **Using type witnesses** when supported by the generic API, instead of unchecked casts.
4. **Extracting complex lambdas** into explicitly typed `Function`s.
5. **Reviewing the API design**: unnecessary wildcards sometimes obscure the `T`/`R` relationship.

Increase generality only when truly needed. A readable API with sufficient flexibility is often more valuable than maximizing wildcards everywhere.

## 11. Type Erasure, Immutability, and Side Effects

### 11.1. Generics and Wildcards Are Primarily Checked at Compile Time

Java generics use **type erasure**: much of the type-argument information is not retained as a reified runtime type object.

~~~java
import java.util.List;

static void inspect(List<? extends Animal> values) {
    System.out.println(values.getClass().getName());
}
~~~

You cannot rely on **`instanceof List<Dog>`** to classify generic arguments at runtime:

~~~java
// DOES NOT COMPILE:
// if (values instanceof List<Dog>) { ... }
~~~

Wildcard annotations do not turn into runtime checks catching bad element types introduced by external sources or raw types.

### 11.2. Raw Types and Unchecked Casts Break Type Safety

~~~java
import java.util.ArrayList;
import java.util.List;

List<Dog> dogs = new ArrayList<>();

// Legacy code using raw types can bypass checks:
// List raw = dogs;
// raw.add(new Animal("Not a dog"));
~~~

The compiler emits **unchecked/rawtypes** warnings, yet the code risks **`ClassCastException`** on retrieval. Never use raw types or unchecked casts to work around an inference error solvable via proper PECS bounds.

### 11.3. Read-Only Is Not Built Into `List`

A parameter **`List<? extends Animal>`** does not mean the list cannot be modified via another reference:

~~~java
List<Dog> dogs = new ArrayList<>();
List<? extends Animal> view = dogs;

dogs.add(new Dog("Milo")); // Mutated through original reference.
Animal first = view.get(0);
~~~

PECS restricts **operations allowed through the wildcard reference**, without making the object immutable. If an API needs snapshot data, define copying, ownership, unmodifiable wrappers, or immutable structures explicitly.

### 11.4. General Generic APIs Do Not Guarantee Pure Functions

~~~java
static <T, R> R applyOnce(
        T value,
        java.util.function.Function<? super T, ? extends R> fn) {
    return fn.apply(value);
}
~~~

This signature says nothing about whether `fn` logs, reads the clock, mutates state, or sends HTTP requests. If business logic requires purity for reasoning and testing, enforce **effect conventions and I/O boundaries** outside Java's standard `Function` type system.

Do not confuse "clean generics" with "side-effect-free" or "thread-safe." Type safety and purity are distinct properties.

## 12. Process for Choosing Generics and Wildcards in Function-Based APIs

When writing a method that accepts or returns callbacks, follow these steps:

1. **Write the callback's SAM:** `A apply(T)`, `void accept(T)`, `R get()`, etc.
2. **Identify data passed into the callback:** arguments supplied by the API to the lambda → **`? super T`**.
3. **Identify data returned by the callback to the API:** results read by the API as `R` → **`? extends R`**.
4. **Check other sources/sinks in the API:** sources `Iterable<? extends T>`, sinks `Collection<? super R>`.
5. **Use named type parameters to link positions:** `<T,R>` connects source element type and callback result.
6. **Choose the API's published return type:** prefer `List<R>`, `R`, `Function<T,R>` when exact contracts hold; use wildcards only with clear reason.
7. **Test with subtypes and supertypes:** do `List<Dog>`, `Function<Animal,String>`, and `Collection<Object>` work?
8. **Test invalid cases:** `Function<Cat,String>` must be rejected if the method passes `Dog`.
9. **Account for errors and effects:** `null`, exceptions, mutable state, parallel streams; wildcards do not solve them.

### Quick Decision Tree

~~~mermaid
flowchart TD
    A["How is type T used at this position?"] --> B{"Does API read out as T?"}
    B -->|Yes| C["Producer: ? extends T"]
    B -->|No| D{"Does API pass T in?"}
    D -->|Yes| E["Consumer: ? super T"]
    D -->|No| F["Need exact type link?"]
    F -->|Yes| G["Use type variable T"]
    F -->|No| H["Consider wildcard ?"]
    C --> I["For Function: input T uses super"]
    E --> I
    I --> J["Function output R uses extends"]
~~~

This diagram guides recognizing **usage direction**, not a syntax rule to apply blindly. When a method both reads and writes the same type, **define a tighter type link** instead of forcing `extends`/`super` everywhere.

### Final Decision Table

| Purpose | Typical Appropriate Signature |
| --- | --- |
| Iterate `Animal`s from various subtype lists | `Iterable<? extends Animal>` |
| Insert `Dog` into any collection able to hold `Dog` | `Collection<? super Dog>` |
| Accept a function mapping `T` to `R` | `Function<? super T, ? extends R>` |
| Accept a predicate for `T` | `Predicate<? super T>` |
| Accept an action consuming `T` | `Consumer<? super T>` |
| Accept a source producing `R` | `Supplier<? extends R>` |
| Accept a two-argument function taking `A`/`B`, returning `R` | `BiFunction<? super A, ? super B, ? extends R>` |
| Return a factory-built `Function` with a clear contract | `Function<T,R>` |
| Return a newly built result collection | `List<R>` or another concrete result type |

**PECS is a rule about data direction, not magic syntax.** Understanding how a method *uses* a callback matters far more than memorizing question marks.

## 13. Complete Java Example: Generic API Accepting and Returning Functions

Place the code below in **`PecsDemo.java`** and compile on Java 8+. It demonstrates **a function accepting `Animal`** processing **a list of `Dog`s**, and a factory accepting flexible callbacks while returning a clearly typed **`Function<Dog,String>`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Supplier;

public final class PecsDemo {
    static class Animal {
        private final String name;

        Animal(String name) {
            this.name = name;
        }

        String getName() {
            return name;
        }
    }

    static final class Dog extends Animal {
        Dog(String name) {
            super(name);
        }
    }

    static <T, R> List<R> mapFlexible(
            List<? extends T> source,
            Function<? super T, ? extends R> mapper) {
        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    static <T> Function<T, String> createLabeler(
            String prefix,
            Function<? super T, ? extends CharSequence> toText) {
        return value -> prefix + toText.apply(value);
    }

    static void consumeDog(
            Dog value,
            Consumer<? super Dog> consumer) {
        consumer.accept(value);
    }

    static Animal obtainAnimal(
            Supplier<? extends Animal> supplier) {
        return supplier.get();
    }

    public static void main(String[] args) {
        List<Dog> dogs = Arrays.asList(
            new Dog("Milo"),
            new Dog("Luna")
        );

        Function<Animal, String> getName = Animal::getName;
        List<String> names = mapFlexible(dogs, getName);

        if (!names.equals(Arrays.asList("Milo", "Luna"))) {
            throw new AssertionError("Incorrect map result");
        }

        Function<Dog, String> dogLabel =
            createLabeler("Pet: ", getName);

        if (!"Pet: Milo".equals(dogLabel.apply(dogs.get(0)))) {
            throw new AssertionError("Incorrect factory result");
        }

        Consumer<Animal> showName =
            animal -> System.out.println(animal.getName());
        consumeDog(dogs.get(1), showName); // Luna

        Supplier<Dog> newDog =
            () -> new Dog("Nova");
        Animal created = obtainAnimal(newDog);
        System.out.println(created.getName()); // Nova

        System.out.println(names); // [Milo, Luna]
    }
}
~~~

**Checkpoint:** The compiler allows `Function<Animal,String>` where the API **passes `Dog` into the callback**. It also allows `Supplier<Dog>` where the API **reads an `Animal` from the callback**. No unchecked casts, no forcing every `Function` to `Object`, and no custom framework needed.

For `map`, when callbacks and data are pure, the API is easy to reason about: each element is transformed and collected into a new list. Yet **generics and wildcards themselves do not prove callback purity**; if `getName` or another callback performs I/O, side effects still execute when called.

## 14. Common Misconceptions

### 14.1. "Dog extends Animal, so `Function<Dog,R>` also extends `Function<Animal,R>`"

False. `Function<Dog,R>` **accepts only `Dog`**; it does not promise to handle an arbitrary `Animal`. Conversely, `Function<Animal,R>` handles `Dog`, yet Java still requires wildcards or an adapter to express the type compatibility at the use site.

### 14.2. "Every generic parameter should use `? extends`"

False. A `Consumer<? extends Dog>` might actually expect an unknown narrower `Dog` subtype; callers cannot safely pass an arbitrary `Dog`. **Callback inputs use `super`** when callers pass `Dog` in.

### 14.3. "`Function` result uses `? super` because it is returned to the caller"

False. When an API invokes the callback, **`Function` is the producer of result `R`**; to read the result as `R`, use **`? extends R`**. Using `super` could return an overly broad supertype.

### 14.4. "Once you use wildcards, you no longer need `T`/`R` type parameters"

False. Type variables **`T`/`R`** link relationships across source, mapper, and destination. Wildcards express **bounds at one position**, without naming shared relationships across multiple positions.

### 14.5. "Returning `Function<?,?>` is always the most flexible"

Not at all. **`Function<?,?>`** lacks enough type info for callers to safely call `apply` with any specific non-null value. A factory that clearly takes `Dog` and returns `String` should usually return **`Function<Dog,String>`**; overly wide wildcards hurt API usability.

### 14.6. "`List<? extends Animal>` is immutable"

False. Disallowing writes via **one wildcard-typed reference** does not prevent mutating the object via another reference.

### 14.7. "Generics check every type at runtime"

False. **Type erasure**, raw types, reflection, or external inputs can still require runtime schema validation and error handling. The compiler does not replace untrusted input validation.

### 14.8. "PECS makes callbacks safe for parallel execution"

False. Wildcards do not handle shared mutable state, exceptions, race conditions, idempotency, or call ordering. Especially with `Stream.parallel()`, check callback purity and thread safety.

### 14.9. "The more wildcards, the better"

Incorrect. Wildcards add value where they unlock **useful, justified flexibility**. If a method returns a newly created object of a known type, return the concrete type instead of forcing callers to deal with unnecessary wildcard captures.

## 15. Practice Exercises

### Exercise 1 — Classifying Producer and Consumer

For each operation, determine whether to use **`? extends`** or **`? super`**:

1. A method reading `Animal`s from a `List` that may contain `Dog`s.
2. A method adding a `Dog` into a `List` that may hold `Animal`s.
3. A method invoking a callback with a `Dog`.
4. A method accepting a zero-argument callback expected to return an `Animal`.

Explain the data direction in each case.

### Exercise 2 — Choosing the Exact `Function` Type

An API takes `T` values, passes each to a callback, and reads the result as `R`. Choose from four types:

~~~java
Function<T, R>
Function<? extends T, ? super R>
Function<? super T, ? extends R>
Function<? super R, ? extends T>
~~~

Which is **most flexible while remaining type-safe** here? Explain each wildcard.

### Exercise 3 — Reasoning About Subtypes and Supertypes

Given:

~~~java
class Animal {}
class Dog extends Animal {}

Function<Animal, String> name = animal -> "Animal";
~~~

Explain:

1. Can **`name.apply(new Dog())`** be called?
2. Can **`Function<Dog,String> exact = name`** be assigned directly?
3. Can **`Function<? super Dog,? extends CharSequence> flexible = name`** be assigned?
4. Why does the compiler guarantee the result of `flexible.apply(new Dog())` only as `CharSequence`?

### Exercise 4 — Completing a List Transformation API

Fill in the missing wildcards:

~~~java
static <T, R> List<R> mapAll(
        List<? ... T> source,
        Function<? ... T, ? ... R> mapper) {
    List<R> result = new ArrayList<>();
    for (T item : source) {
        result.add(mapper.apply(item));
    }
    return result;
}
~~~

Write a call using **`List<Dog>`** and **`Function<Animal,String>`** without casts.

### Exercise 5 — Choosing a Factory Signature

A factory accepts **`String prefix`** and **`Function<? super T, ? extends CharSequence> stringify`**, then returns a callback usable with `T` to produce a `String` label.

Identify the right return type:

~~~java
Function<T, String>
Function<? super T, ? extends CharSequence>
Function<?, ?>
~~~

When a factory promises exact input/output types, why is an exact return type usually better than wildcards?

### Exercise 6 — `Consumer` and `Supplier`

Given:

~~~java
Consumer<Animal> printAnimal =
    animal -> System.out.println(animal);
Supplier<Dog> createDog =
    () -> new Dog();
~~~

Write two methods:

- **`processDog(Dog, ...)`** able to accept `printAnimal`.
- **`readAnimal(...)`** able to accept `createDog` and return `Animal`.

Explain why **the two wildcards point in opposite directions**.

### Exercise 7 — `BiFunction` with Three Type Directions

A method receives **`Dog`**, **`Integer`**, and a callback producing **`CharSequence`**. The actual callback is **`BiFunction<Animal,Number,String>`**.

Write the `BiFunction` parameter signature allowing that callback safely. Explain the placement of **`? super`** and **`? extends`**.

### Exercise 8 — Reading Standard APIs Yourself

Without checking docs, deduce from PECS why:

~~~java
Stream<T>.map(Function<? super T, ? extends R>)
Optional<T>.map(Function<? super T, ? extends U>)
Function<T,R>.andThen(Function<? super R, ? extends V>)
~~~

all follow the **`super` input, `extends` output** pattern for callbacks.

### Exercise 9 — Source, Destination, and Mapper

Complete the signature:

~~~java
static <A, B> void transfer(
        Iterable<? ... A> source,
        Collection<? ... B> target,
        Function<? ... A, ? ... B> mapper);
~~~

Why can **`Collection<Object>`** serve as the destination for `String` results?

### Exercise 10 — Wildcards in Return Types

A method returns **`Function<? super Dog,? extends CharSequence>`**. Callers can pass `Dog` to `apply` and receive `CharSequence`. Yet why can it not be assigned directly to **`Function<Dog,CharSequence>`**?

Propose a simpler return type if the factory genuinely constructs a function taking `Dog` and returning `String`.

### Exercise 11 — Wildcard Capture

Why can a method taking **`List<?> source`** and **`List<?> target`** not directly pass `source.get(0)` to `target.add(...)`?

Rewrite using **`<T>`**, **`List<? extends T>`**, and **`List<? super T>`** to ensure compatibility.

### Exercise 12 — Measured Generalization

Evaluate these two APIs:

~~~java
static <T, R> R convert(
    T value,
    Function<? super T, ? extends R> mapper);

static Function<? super Dog, ? extends CharSequence>
    makeDogLabeler(String prefix);
~~~

Which uses wildcards more usefully? Should the second API return **`Function<Dog,String>`** if its implementation actually satisfies that contract?

### Exercise 13 — Type Safety vs. Purity

A callback accepts `Animal`, increments a global counter, and returns its `String` name. It fits **`Function<? super Dog,? extends CharSequence>`** cleanly. Can it be considered pure or safely used in a parallel stream by default? State the boundary between **type safety** and **effect safety**.

### Exercise 14 — Spotting the Mistake

Given an API with `Dog` input and `CharSequence` output, fix:

~~~java
static CharSequence use(
    Dog dog,
    Function<? extends Dog, ? super CharSequence> wrong) {
    // Cannot safely call apply(dog) and read CharSequence.
    return null;
}
~~~

Explain individually why each wildcard points the wrong way.

### Exercise 15 — Designing a Composition API

Write a generic helper accepting two sequential functions **`A → B`** and **`B → C`** using PECS, returning **`Function<A,C>`**. Can this helper work with:

- `Function<Animal,String>` getting a name,
- `Function<CharSequence,Integer>` getting length,
- to produce `Function<Dog,Integer>`?

Sketch the value flow `A -> B -> C`.

## 16. Reference Answers and Self-Check

**Exercise 1.** (1) `List<? extends Animal>`, because the list **supplies `Animal`s**; (2) `List<? super Dog>`, because the list **accepts `Dog`s**; (3) `Consumer<? super Dog>` or `Function<? super Dog,...>`, because the callback **consumes `Dog`**; (4) `Supplier<? extends Animal>`, because the callback **produces `Animal` or a subtype**.

**Exercise 2.** **`Function<? super T, ? extends R>`**. Input must accept `T` (or a supertype); output must supply `R` (or a subtype). `Function<T,R>` is safe yet less flexible across subtype/supertype combinations.

**Exercise 3.** (1) Yes: `Animal` accepts `Dog`. (2) No: Java generics are invariant. (3) Yes: `Animal` is a supertype of `Dog`, `String` is a subtype of `CharSequence`. (4) Because **`? extends CharSequence`** does not promise exact `String`, so the compiler guarantees only `CharSequence`.

**Exercise 4.** Signature:

~~~java
static <T, R> List<R> mapAll(
        List<? extends T> source,
        Function<? super T, ? extends R> mapper) {
    List<R> result = new ArrayList<>();
    for (T value : source) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

Example **`List<String> names = mapAll(dogs, animalName)`**, where `dogs` is `List<Dog>` and `animalName` is `Function<Animal,String>`.

**Exercise 5.** **`Function<T,String>`**. The factory knows the returned `Function` always takes `T` and returns `String`, sparing callers unnecessary wildcard captures. The factory's input still uses `Function<? super T,? extends CharSequence>`.

**Exercise 6.** Example:

~~~java
static void processDog(
        Dog dog, Consumer<? super Dog> consumer) {
    consumer.accept(dog);
}

static Animal readAnimal(
        Supplier<? extends Animal> supplier) {
    return supplier.get();
}
~~~

`Consumer` accepts `Dog` → `super`. `Supplier` produces `Animal` → `extends`.

**Exercise 7.** **`BiFunction<? super Dog, ? super Integer, ? extends CharSequence>`**. `BiFunction<Animal,Number,String>` fits because both arguments use wide enough supertypes and the return type is a compatible subtype.

**Exercise 8.** `Stream.map` and `Optional.map` pass `T` elements into the callback and read `R`/`U` out of it. `Function.andThen` passes the first `Function`'s `R` into `after` and reads `V` out. Every direction matches `Function`'s PECS pattern.

**Exercise 9.** Answer:

~~~java
static <A, B> void transfer(
        Iterable<? extends A> source,
        Collection<? super B> target,
        Function<? super A, ? extends B> mapper);
~~~

`Collection<Object>` is a valid destination when `B` is `String` because it can accept `String` values.

**Exercise 10.** Wildcards only guarantee calling with `Dog` and reading `CharSequence`, not that the two type arguments are literally `Dog` and `CharSequence`. If the factory truly promises `String` from `Dog`, declare **`Function<Dog,String>`**.

**Exercise 11.** Two **`?`** wildcards can represent two unrelated element types. Use a named type variable `T` to link source and target:

~~~java
static <T> void copyFirst(
        List<? extends T> source,
        List<? super T> target) {
    if (!source.isEmpty()) target.add(source.get(0));
}
~~~

**Exercise 12.** `convert` accepts a flexible callback, so wildcards help. The factory returns a `Function` with a specific contract and should normally expose `Function<Dog,String>` to callers. Not every generic position needs a wildcard.

**Exercise 13.** The callback has side effects via the counter, so it is impure under the standard model. PECS only proves type-safe invocation and reading. Parallel execution requires assessing thread safety, ordering, determinism, and side effects.

**Exercise 14.** Fix to:

~~~java
static CharSequence use(
        Dog dog,
        Function<? super Dog, ? extends CharSequence> correct) {
    return correct.apply(dog);
}
~~~

Input **`? extends Dog`** is wrong because the callback might accept only an unknown narrow `Dog` subtype; result **`? super CharSequence`** is wrong because it could return `Object`, unusable as `CharSequence`.

**Exercise 15.** Helper:

~~~java
static <A, B, C> Function<A, C> chain(
        Function<? super A, ? extends B> first,
        Function<? super B, ? extends C> second) {
    return value -> second.apply(first.apply(value));
}
~~~

With `A = Dog`, the function taking `Animal` is broad enough; its `String` output is handled by the function taking `CharSequence`; `C = Integer`. Hence **`Function<Dog,Integer>`** is produced.

### Post-Lesson Self-Check Questions

Without looking at the tables, answer quickly:

1. **Who passes `T` into `Function.apply`?** The API invoking the callback; hence the callback must accept **`T` or a supertype of `T`**.
2. **Who receives `R` returned by `Function.apply`?** The API reading the result as `R`; hence the callback must return **`R` or a subtype of `R`**.
3. **Who uses a `Function` returned by a factory?** The caller; if the factory knows the exact contract, expose concrete **`Function<T,R>`** so callers can use it easily.

## Key Takeaways

- **Java generics are invariant by default.** `Dog extends Animal` does not create a subtype relationship between **`Function<Dog,R>`** and **`Function<Animal,R>`**.
- **PECS = Producer Extends, Consumer Super.** For `Function<T,R>`, **`T` is a consumed input** and **`R` is a produced output**, so APIs **accepting a `Function`** typically write **`Function<? super T,? extends R>`**.
- For functional interfaces: **`Consumer`/`Predicate`/`Comparator`** generally take **`? super T`**; **`Supplier`** generally uses **`? extends R`**; **`BiFunction`** uses `super` for both inputs and `extends` for output.
- One API can combine **`Iterable<? extends A>`**, **`Function<? super A,? extends B>`**, and **`Collection<? super B>`** in a single type-safe pipeline.
- **Accepting flexible callbacks** does not mean **returning vague callbacks**. When a factory genuinely provides a `Function` taking `T` and returning `R`, returning **`Function<T,R>`** is usually clearer than wildcards.
- Wildcards do not replace all **named type variables**. Use `<T,R>` to link relationships across positions; when needed, generic helpers perform **capture conversion**.
- **Type erasure**, `null`, exceptions, mutable state, and side effects are separate concerns. PECS improves compile-time reuse and type safety without making callbacks pure.

When designing higher-order functions in Java, always trace data flow from **source**, through **callback**, to **result**. Once you identify where **data goes in** and where **data comes out**, **`super`/`extends`** directions follow naturally, making your generic APIs both flexible and faithful to your program's type contracts.
