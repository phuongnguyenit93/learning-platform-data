# Function Types, Variance, and Limits of Genericity

In functional programming, a function is not merely callable code—it is **a typed value**. When passing functions as arguments, returning functions from other functions, or composing pipelines, we need to know **which function can safely substitute for another**. For example, can a function handling *any animal* stand in where handling *dogs* is expected? Can a function returning a *dog* satisfy a requirement to return an *animal*? Why does Java use syntax like **`Function<? super T, ? extends R>`**, while TypeScript offers **`strictFunctionTypes`**?

These questions belong to **function types and variance**. They are not isolated syntax quirks; they follow directly from **safe substitutability**: which inputs a call site may pass, and which outputs it is entitled to expect.

This lesson also examines the **limits of genericity**. Making a function generic enables reuse across many types, yet does not magically let it perform every operation, enforce all invariants, eliminate side effects, or express every runtime relationship. Static type systems catch many bugs prior to execution; **runtime validation, I/O boundaries, business proofs, and tests** remain indispensable.

This content belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects function types with pure functions, immutable data, higher-order functions, composition, generic abstractions, and reasoning about side effects. Primary examples use **TypeScript in strict mode** and **Java 8+ with generics/functional interfaces**; exercises stress explaining design trade-offs rather than rote copying.

## Learning Objectives

After this lesson, you will be able to:

1. Read types **`A → B`** and distinguish input types, output types, generic types, and higher-order function types.
2. Explain **subtyping**, substitutability, and how data types shape callback contracts.
3. Prove why **function parameters are contravariant** and **function return types are covariant** in a sound function type model.
4. Recognize **invariance** and explain why mutable collections cannot freely substitute along subtype hierarchies.
5. Configure TypeScript with **`strictFunctionTypes`** and distinguish function properties from method signatures.
6. Use Java **`Function`, `Predicate`, `Consumer`, and `Supplier`**, paired with **`? super`** and **`? extends`** wildcards, to build reusable HOFs.
7. Explain **PECS — Producer Extends, Consumer Super** without applying it mechanically regardless of data flow direction.
8. Understand **parametric polymorphism**, type inference, generic constraints, and what a generic function cannot assume on its own.
9. Contrast static guarantees in TypeScript/Java with JSON runtime validation, type erasure, casts, `null`, and runtime effects.
10. Build a business pipeline from compatible function types, test safe paths, and identify where checks outside the type system are required.

## 1. What Does a Function Type Tell Us?

### 1.1. From mathematical mapping to function type

A function from A to B is written:

\[
f:A\longrightarrow B
\]

meaning that whenever we pass a valid input **of type A**, the function is expected to return a value **of type B** (when completing normally per contract). For example:

~~~typescript
const lengthOf = (text: string): number => text.length;
~~~

`lengthOf` has type **(text: string) => number**, corresponding to **String → Number**. The signature specifies the **accepted input domain** and **output shape**, without telling us execution latency or whether logs are written.

### 1.2. Function types are values that can be passed around

~~~typescript
type TextToNumber = (text: string) => number;

function applyToText(
  text: string,
  operation: TextToNumber
): number {
  return operation(text);
}

const countLetters: TextToNumber =
  value => value.length;

console.log(applyToText("functional", countLetters)); // 10
~~~

**`applyToText`** is a higher-order function because it accepts another function. TypeScript uses the function type to verify callback compatibility.

### 1.3. Function types that return functions

~~~typescript
type Transform = (value: number) => number;
type TransformFactory = (factor: number) => Transform;

const multiplyBy: TransformFactory =
  factor => value => value * factor;

const triple = multiplyBy(3);
console.log(triple(5)); // 15
~~~

Here **`TransformFactory`** takes a number and returns **another function**, rather than returning a number immediately. Read it as:

~~~text
Transform:         Number -> Number
TransformFactory:  Number -> (Number -> Number)
~~~

Reading parentheses accurately is foundational for higher-order functions and currying.

### 1.4. A function's type does not prove purity

~~~typescript
let calls = 0;
const counted: (n: number) => number = n => {
  calls += 1;
  return n * 2;
};
~~~

**`counted`** shares the exact same type as pure `n => n * 2`, yet mutates `calls`. Standard TypeScript function types and Java functional interfaces **do not encode side effects**. Types describe data shapes; controlling effects requires **architecture, discipline, dedicated effect types, or testing**.

### 1.5. Multiple parameters and call shapes

~~~typescript
type Combine = (left: number, right: number) => number;

const add: Combine = (a, b) => a + b;
~~~

A two-parameter function **(A,B) → C** differs in call shape from **A → (B → C)**. Currying produces chained single-argument functions without making the two signatures identical in type or invocation. Adapters convert between them when needed:

~~~typescript
function curry<A, B, C>(
  operation: (a: A, b: B) => C
): (a: A) => (b: B) => C {
  return a => b => operation(a, b);
}

console.log(curry(add)(4)(5)); // 9
~~~

## 2. Subtyping: When Can One Value Substitute for Another?

### 2.1. Wider vs. narrower types

Suppose **Dog** is a kind of **Animal**: every `Dog` satisfies everything expected of an `Animal`, while not every `Animal` is a `Dog`.

~~~typescript
type Animal = Readonly<{
  name: string;
}>;

type Dog = Readonly<{
  name: string;
  breed: string;
}>;

const dog: Dog = {
  name: "Milo",
  breed: "Shiba"
};

const animal: Animal = dog; // Valid.
~~~

TypeScript is **structurally typed**: `Dog` is compatible with `Animal` because `Dog` carries every property `Animal` requires. In Java, subtyping is declared via `extends`/`implements`. **Subtyping mechanics vary by language**, yet the safety question stays constant: what may callers access after substitution?

### 2.2. Standard value assignment direction

~~~typescript
const anotherAnimal: Animal = { name: "Turtle" };

// Invalid: Animal may lack breed.
// const unsafeDog: Dog = anotherAnimal;
~~~

When a receiver requires `Dog`, it may read `breed`. An arbitrary `Animal` makes no guarantee about `breed`, blocking reverse assignment.

### 2.3. Substitutability depends on contract

Where a function expects **`Animal`**, we can safely pass `Dog`. Where a function expects **`Dog`**, passing `Animal` is unsafe because `Animal` may lack `Dog`-specific data.

~~~typescript
function displayName(value: Animal): string {
  return value.name;
}

function displayBreed(value: Dog): string {
  return value.breed;
}

console.log(displayName(dog)); // Milo
// displayBreed(anotherAnimal); // Wrong type.
~~~

Type substitutability does not mean every override preserves domain behavior: if a subclass breaks behavioral invariants, the compiler may stay silent. **Syntactic subtyping** is necessary, not sufficient proof of domain invariants.

### 2.4. Three fundamental variance relationships

| Concept | Compact definition | Intuition |
| --- | --- | --- |
| **Covariance** | If A <: B then F<A> <: F<B> | Subtype direction is preserved |
| **Contravariance** | If A <: B then F<B> <: F<A> | Subtype direction reverses |
| **Invariance** | Neither direction substitutes freely | Both reading and writing would conflict |

Notation **A <: B** reads "`A` is a subtype of `B`" in the active type system. **Variance depends on the position where a type appears inside a construct**, not a single label stamped blindly on every generic type.

### 2.5. Ask the right questions instead of memorizing arrows

When evaluating an API taking a callback:

- Which kinds of arguments will the caller **pass into the callback**?
- May the callback **accept something wider**, or must it demand something narrower?
- How will the caller consume the **returned value**?
- May the callback **return something narrower**, or something wider?

Your answers lead directly to function variance rules.

## 3. Why Are Function Inputs Reversed and Outputs Preserved?

### 3.1. Scenario: needing a `Dog → Animal` function

Suppose an API expects:

\[
\mathrm{expected}:\mathrm{Dog}\rightarrow\mathrm{Animal}
\]

It will **only pass `Dog`s into the callback**, and **only expects an `Animal` back**.

A function **`Animal → Dog`** satisfies both promises:

1. The API passes a `Dog`. Since every `Dog` is an `Animal`, a function accepting `Animal` handles it.
2. The function returns a `Dog`. Since every `Dog` is an `Animal`, the API gets an `Animal`.

That is safe substitution: **accept wider inputs, return narrower outputs**.

### 3.2. What is unsafe?

A **`Dog → Dog`** function cannot substitute everywhere **`Animal → Animal`** is expected: a caller holding `Animal → Animal` can pass **a non-`Dog` `Animal`**, causing `Dog → Dog` to read a missing `breed`. The fault here is **overly narrow parameter requirements**.

Likewise, **`Dog → Animal`** cannot substitute for **`Dog → Dog`**, because callers are entitled to read `breed` from the output, yet the function only promises `Animal`.

### 3.3. General rule

Whenever \(A_1 <: A_2\) and \(B_1 <: B_2\), safe function subtyping gives:

\[
(A_2\rightarrow B_1)\;<:\;(A_1\rightarrow B_2)
\]

In plain terms:

- **Contravariant inputs:** a function accepting a **wider** parameter type can stand in for one expecting a narrower parameter type.
- **Covariant outputs:** a function returning a **narrower** type can stand in for one expected to return a wider type.

This is why function types are described as **contravariant in parameter position and covariant in return position** in sound function-type systems.

### 3.4. Data flow diagram

~~~mermaid
flowchart LR
    A["Caller supplies Dog"] --> B["Function accepts Animal"]
    B --> C["Function returns Dog"]
    C --> D["Caller consumes result as Animal"]
~~~

The left arrow shows **accepting wider**; the right arrow shows **returning narrower**. Never collapse both into "functions are covariant" or "generics are always invariant".

### 3.5. Connection to preconditions and postconditions

In terms of behavioral substitutability:

- A substitute must never **demand stronger preconditions** than promised by the contract.
- A substitute must never **guarantee weaker postconditions** than the caller expects.

Accepting `Animal` instead of `Dog` **weakens input preconditions**. Returning `Dog` instead of `Animal` **strengthens output postconditions**.

Still, **static types never encode all business pre/postconditions**. An `Animal` handler assuming non-empty `name` can still fail on bad values; validation and tests remain essential.

## 4. TypeScript: Function Parameter Contravariance

### 4.1. Enable the right compiler check

To observe this rule accurately in TypeScript, enable **`strict`** (or at least **`strictFunctionTypes`**) in your practice project's `tsconfig`:

~~~json
{
  "compilerOptions": {
    "strict": true,
    "target": "ES2020",
    "module": "commonjs"
  }
}
~~~

This is an **illustrative configuration**, not a request to modify module configs elsewhere. With `strictFunctionTypes` disabled, TypeScript treats many callback assignments as **bivariant**, hiding valuable type errors.

### 4.2. An `Animal` callback works where `Dog` is sent

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

type Handler<T> = (value: T) => void;

const describeAnimal: Handler<Animal> = value => {
  console.log("Animal:", value.name);
};

const acceptDog: Handler<Dog> = describeAnimal;

acceptDog({ name: "Milo", breed: "Shiba" });
// Animal: Milo
~~~

**`Handler<Animal>`** handles any `Animal`, so it handles `Dog`. Assigning `Handler<Animal>` to `Handler<Dog>` goes **against the subtype order of data**—contravariance.

### 4.3. A `Dog`-only callback cannot accept arbitrary `Animal`s

~~~typescript
const describeDog: Handler<Dog> = value => {
  console.log("Breed:", value.breed);
};

// Under strictFunctionTypes:
// const acceptAnimal: Handler<Animal> = describeDog;
// Type error: caller could pass an Animal lacking breed.
~~~

If permitted, a caller could invoke `acceptAnimal({name:"Turtle"})`, making the dog-specific callback access `breed` on an object without one. **That is why the compiler rejects it**—not out of arbitrary strictness.

### 4.4. Contravariance also governs predicates

~~~typescript
type Predicate<T> = (value: T) => boolean;

const hasName: Predicate<Animal> =
  animal => animal.name.length > 0;

const checkDog: Predicate<Dog> = hasName;

console.log(
  checkDog({ name: "Milo", breed: "Shiba" })
); // true
~~~

`Predicate<Animal>` inspects `Dog` safely since it only reads `Animal` fields. `Predicate<Dog>` reading `breed` cannot safely run where arbitrary `Animal`s may arrive.

### 4.5. Do not confuse "usable where `Dog` is sent" with "mutating into `Dog`"

Assigning `Handler<Animal>` to `Handler<Dog>` **never alters the function body**, and runtime inputs are still `Dog`s. We change **the safe static reference type at the call site**, not runtime behavior.

### 4.6. Assignment direction summary

| Source | Target | Under `strictFunctionTypes` | Reason |
| --- | --- | --- | --- |
| `Handler<Animal>` | `Handler<Dog>` | Valid | Function handles every `Dog` |
| `Handler<Dog>` | `Handler<Animal>` | Invalid | Some `Animal`s are not `Dog`s |
| `Predicate<Animal>` | `Predicate<Dog>` | Valid | Accepts wider input |
| `Predicate<Dog>` | `Predicate<Animal>` | Invalid | Demands overly narrow input |

This table assumes **`Handler` and `Predicate` are function types**, not method signatures subject to TypeScript's bivariance exception covered next.

## 5. TypeScript: Return Covariance and Two-Ended Functions

### 5.1. A `Dog` factory satisfies an `Animal` factory slot

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

type Factory<T> = () => T;

const makeDog: Factory<Dog> =
  () => ({ name: "Milo", breed: "Shiba" });

const makeAnimal: Factory<Animal> = makeDog;
console.log(makeAnimal().name); // Milo
~~~

Callers of `makeAnimal` only expect an **`Animal`**. Returning **`Dog`** fulfills that guarantee, so **`Factory<Dog> → Factory<Animal>`** preserves subtype direction.

### 5.2. The reverse direction is unsafe

~~~typescript
const makeGenericAnimal: Factory<Animal> =
  () => ({ name: "Turtle" });

// Invalid:
// const makeRequiredDog: Factory<Dog> = makeGenericAnimal;
~~~

Callers expecting `Factory<Dog>` have the right to read **`breed`**. `Factory<Animal>` only promises `name`, so it cannot substitute.

### 5.3. Accepting wider and returning narrower together

~~~typescript
type Transform<A, B> = (value: A) => B;

const animalToDog: Transform<Animal, Dog> = animal => ({
  name: animal.name,
  breed: "Unknown"
});

// Call site only supplies Dog and only needs Animal.
const dogToAnimal: Transform<Dog, Animal> = animalToDog;

const result: Animal = dogToAnimal({
  name: "Milo",
  breed: "Shiba"
});
console.log(result.name); // Milo
~~~

This purely illustrates **type compatibility**. Assigning `breed="Unknown"` is not suggested as real pet-domain policy—it simply shows a function accepting `Animal` and returning `Dog` fits a `Dog → Animal` requirement.

### 5.4. Summary rules

Given:

~~~text
Dog <: Animal

Inputs:
  (Animal -> void) <: (Dog -> void)

Outputs:
  (() -> Dog) <: (() -> Animal)

Both input and output:
  (Animal -> Dog) <: (Dog -> Animal)
~~~

**Note:** `<:` here denotes safe substitutability in strict TypeScript function types—not equality of function objects or identical side effects.

### 5.5. Multi-argument functions

In `(A,B) → C`, both **`A` and `B` sit in contravariant input positions** while **`C` sits in covariant output position**. However, arity, optional parameters, rest parameters, and overloads introduce additional rules; never inspect only variance arrows without checking parameter counts and optionality.

## 6. TypeScript: Method Bivariance and Soundness Escape Hatches

### 6.1. Why does the compiler sometimes permit unsafe assignment?

In TypeScript, **`strictFunctionTypes`** checks standard function-type syntax contravariantly on parameters, yet **method declarations (and constructors) remain a historical exception**: method parameters are checked bivariantly for backwards compatibility with existing APIs.

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

interface AnimalMethod {
  handle(value: Animal): void;  // Method signature.
}

interface DogMethod {
  handle(value: Dog): void;
}

const onlyDogs: DogMethod = {
  handle(value) {
    console.log(value.breed.toUpperCase());
  }
};

// TypeScript may allow this due to method bivariance:
const apparentlyAnyAnimal: AnimalMethod = onlyDogs;

// Do not call this with a non-Dog because breed is missing at runtime:
// apparentlyAnyAnimal.handle({ name: "Turtle" });
~~~

**Compiler acceptance does not prove every runtime call is safe** when a type system intentionally includes pragmatic holes. Keep this limit in mind when designing callback interfaces.

### 6.2. Function-valued properties enforce strict contravariance

~~~typescript
interface AnimalCallback {
  handle: (value: Animal) => void; // Function property.
}

interface DogCallback {
  handle: (value: Dog) => void;
}

const onlyDogsProperty: DogCallback = {
  handle: dog => console.log(dog.breed)
};

// Invalid under strictFunctionTypes:
// const unsafe: AnimalCallback = onlyDogsProperty;
~~~

When strict contravariant callback safety is desired, prefer **function-valued properties** with `strict` enabled rather than method shorthand.

### 6.3. Where bivariant callbacks appear

Some TypeScript standard library and ecosystem types intentionally leverage bivariant callbacks for ergonomic compatibility. Recognizing a **bivariance trade-off** keeps you from mistaking an intentional escape hatch for a soundness rule.

### 6.4. Structural typing and casts

Because TypeScript is structurally typed, objects matching required properties satisfy interfaces without explicit `extends`. Conversely, **`as Dog`** or **`as any`** overrides compiler skepticism without changing runtime reality:

~~~typescript
const suspicious: unknown = { name: "Turtle" };

// Unsafe without validation:
// const forced = suspicious as Dog;
// console.log(forced.breed.toUpperCase());
~~~

**Type assertions neither add missing fields nor validate data.** Fix data models or add runtime validation rather than silencing variance errors with casts.

### 6.5. Better design choices

If a handler genuinely handles every `Animal`, implement it using `Animal` fields only. If policy applies strictly to `Dog`, require `Dog` at callers or introduce an explicit **type guard/validator** beforehand—never fake generality via casts.

## 7. Java: Functional Interfaces and Generic Invariance

### 7.1. Java lacks standalone function-type syntax like TypeScript

Since Java 8, behavior is passed via **functional interfaces**:

| Java type | Single abstract method | Conceptual type |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T value)` | T → R |
| `Predicate<T>` | `boolean test(T value)` | T → boolean |
| `Consumer<T>` | `void accept(T value)` | T → void |
| `Supplier<T>` | `T get()` | () → T |
| `BiFunction<T,U,R>` | `R apply(T t, U u)` | (T,U) → R |
| `UnaryOperator<T>` | `T apply(T value)` | T → T |
| `ToIntFunction<T>` | `int applyAsInt(T value)` | T → int |

Example:

~~~java
import java.util.function.Function;

Function<String, Integer> length = String::length;
System.out.println(length.apply("Java")); // 4
~~~

Java lambdas rely on **target functional interface types** to infer parameter and return types. Passing behavior works cleanly, though Java generics do not automatically infer declaration-site variance across generic interfaces.

### 7.2. Java generics are invariant at declaration level

Given:

~~~java
interface Animal {
    String name();
}

final class Dog implements Animal {
    private final String name;
    private final String breed;

    Dog(String name, String breed) {
        this.name = name;
        this.breed = breed;
    }

    public String name() {
        return name;
    }

    public String breed() {
        return breed;
    }
}
~~~

Even though **`Dog implements Animal`**:

~~~java
java.util.function.Function<Animal, Dog> toDog =
    animal -> new Dog(animal.name(), "Unknown");

// Invalid: Java generics are invariant.
// java.util.function.Function<Dog, Animal> adapted = toDog;
~~~

Even though mathematically **Animal → Dog** safely substitutes for **Dog → Animal**, Java forbids assigning **`Function<Animal,Dog>`** directly to **`Function<Dog,Animal>`**. **`Function<T,R>` is an invariant generic interface** under reference assignment.

This does not contradict function variance; it reflects **Java's use-site variance design**, which expresses flexibility via **bounded wildcards at call sites**.

### 7.3. Opening function-accepting APIs with wildcards

~~~java
static void useTransform(
        Dog dog,
        java.util.function.Function<
            ? super Dog, ? extends Animal
        > transform) {
    Animal result = transform.apply(dog);
    System.out.println(result.name());
}
~~~

**`? super Dog`** allows inputs of **`Dog` or any supertype**. **`? extends Animal`** allows outputs of **`Animal` or any subtype**.

Thus you can call:

~~~java
Dog dog = new Dog("Milo", "Shiba");

java.util.function.Function<Animal, Dog> animalToDog =
    a -> new Dog(a.name(), "Unknown");

useTransform(dog, animalToDog); // Valid.
~~~

This is how Java expresses **accept wider, return narrower** in method signatures.

### 7.4. Wildcards do not change the function's underlying type

**`Function<Animal,Dog>`** remains an `Animal -> Dog` object. The method's wildcard signature states that **it only needs a subset of that capability**: passing a `Dog` and consuming an `Animal`. Wildcards create no wrappers and never alter runtime execution.

### 7.5. Invariance applies equally to collections

~~~java
java.util.List<Dog> dogs =
    new java.util.ArrayList<Dog>();

// Invalid:
// java.util.List<Animal> animals = dogs;
~~~

If permitted, callers could add a `Cat` via `animals`, corrupting `List<Dog>`. Invariance blocks that bug.

Safer read-only view:

~~~java
java.util.List<? extends Animal> animals = dogs;

for (Animal animal : animals) {
    System.out.println(animal.name());
}

// Invalid: concrete element subtype unknown.
// animals.add(new Dog("Other", "Shiba"));
~~~

You cannot insert `Dog` into **`List<? extends Animal>`** because the backing list might be `List<Cat>`. Remember also that individual `Dog` objects could still be mutable if their class defines setters; **`? extends` does not provide deep immutability**.

## 8. Java Wildcards and the PECS Rule

### 8.1. Producer Extends

When a container parameter primarily **supplies** `T` values to read:

~~~java
static void printAnimals(
        java.util.List<? extends Animal> source) {
    for (Animal item : source) {
        System.out.println(item.name());
    }
}
~~~

This accepts `List<Dog>`, `List<Cat>`, or `List<Animal>`. **`? extends Animal`** is an upper-bounded wildcard permitting safe `Animal` reads.

### 8.2. Consumer Super

When a container primarily **receives** `Dog`s:

~~~java
static void addDog(
        java.util.List<? super Dog> target,
        Dog dog) {
    target.add(dog);
}
~~~

This accepts `List<Dog>`, `List<Animal>`, or `List<Object>` because all can store a `Dog`. When reading out of **`List<? super Dog>`**, elements only guarantee type **`Object`**, not `Dog`.

### 8.3. PECS is not a blind spell

**PECS: Producer Extends, Consumer Super** is a mnemonic **based on how your method uses a parameter**. Never pick `extends`/`super` from type names alone; ask:

- Does this container **supply** elements we read?
- Does this container **receive** elements we write?
- Does this callback **consume `T` we pass in**, or **produce `T` we read out**?

Thus `Function<T,R>` goes **both ways**: it *consumes* `T` and *produces* `R`. An API applying a function to `T` and collecting `R` normally declares:

~~~java
java.util.function.Function<? super T, ? extends R>
~~~

At input, the function handles at least `T`; at output, it may return any subtype of `R`.

### 8.4. `Predicate` / `Consumer` / `Supplier`

~~~java
java.util.function.Predicate<? super Dog> dogCheck;
java.util.function.Consumer<? super Dog> dogAction;
java.util.function.Supplier<? extends Animal> animalFactory;
~~~

- **`Predicate<? super Dog>`** accepts `Predicate<Animal>`, because it can test any `Dog`.
- **`Consumer<? super Dog>`** accepts `Consumer<Animal>`, because it can consume any `Dog`.
- **`Supplier<? extends Animal>`** accepts `Supplier<Dog>`, because every `Dog` produced is a valid `Animal`.

Never write `Predicate<? extends Dog>` if you intend **to pass a `Dog` into the predicate**: `extends` could match a specialized subtype predicate unable to handle ordinary `Dog`s.

### 8.5. Flexible generic `map` in Java

~~~java
static <T, R> java.util.List<R> mapValues(
        java.util.List<T> values,
        java.util.function.Function<
            ? super T, ? extends R
        > mapper) {
    java.util.Objects.requireNonNull(values, "values");
    java.util.Objects.requireNonNull(mapper, "mapper");

    java.util.List<R> result =
        new java.util.ArrayList<R>();
    for (T value : values) {
        result.add(mapper.apply(value));
    }
    return result;
}
~~~

**`mapValues`** iterates over `T` elements, passes each into a mapper accepting `T` or a supertype, and stores results of `R` or a subtype into `List<R>`. This pairs parametric polymorphism with use-site callback variance.

### 8.6. Passing `Function<Animal,Dog>` to process `List<Dog>`

~~~java
java.util.List<Dog> dogs = java.util.Arrays.asList(
    new Dog("Milo", "Shiba"),
    new Dog("Luna", "Husky")
);

java.util.function.Function<Animal, Dog> remake =
    animal -> new Dog(animal.name(), "Unspecified");

java.util.List<Animal> result =
    mapValues(dogs, remake);
~~~

Java infers **`T = Dog`** and **`R = Animal`** from arguments and target type. `Function<Animal,Dog>` matches **`Function<? super Dog, ? extends Animal>`**.

Wildcard parameters offer far greater flexibility than rigid **`Function<T,R>`**, while keeping static verification that callers pass `Dog`s and consume `Animal`s.

### 8.7. Type inference does not always guess your intent

Java generic inference weighs **target typing**, overloads, and constraints. When inference struggles:

- Assign the callback to a variable with an **explicit functional interface type**.
- Assign the output to a variable with an explicit target type.
- Supply type witnesses such as **`MyClass.<Dog,Animal>mapValues(...)`**.
- Split chained calls into named intermediate variables.

**Never use raw types or unchecked casts** to force an unsafe relationship past the compiler.

## 9. Variance Signatures in Standard Java HOFs

### 9.1. `Function.compose`

In Java 8+, conceptually:

~~~java
<V> Function<V, R> compose(
    Function<? super V, ? extends T> before
)
~~~

Given **`Function<T,R>`**, `before` accepts `V` (or supertype) and returns a value usable as `T` (or subtype). Composed result is **`V → R`**:

\[
(f\circ g)(x)=f(g(x))
\]

Example:

~~~java
java.util.function.Function<Animal, String> displayName =
    Animal::name;
java.util.function.Function<Dog, Dog> normalizeDog =
    dog -> new Dog(dog.name().trim(), dog.breed());

java.util.function.Function<Dog, String> label =
    displayName.compose(normalizeDog);
~~~

**`normalizeDog`** runs first, followed by **`displayName`**. `Dog` returned by `normalizeDog` feeds into `Animal` cleanly.

### 9.2. `Function.andThen`

Conceptual signature:

~~~java
<V> Function<T, V> andThen(
    Function<? super R, ? extends V> after
)
~~~

`after` receives **what the first function outputs**, so it may accept a supertype of `R` and return a subtype of `V`.

~~~java
java.util.function.Function<Dog, Dog> trimName =
    dog -> new Dog(dog.name().trim(), dog.breed());

java.util.function.Function<Animal, String> nameOf =
    Animal::name;

java.util.function.Function<Dog, String> getTrimmedName =
    trimName.andThen(nameOf);
~~~

**`nameOf` accepts `Animal`**, a supertype of `Dog`, so chaining after `trimName` works cleanly.

### 9.3. `Predicate.and`, `Consumer.andThen`, and `Comparator`

Standard JDK combinators rely on the same rules:

~~~java
java.util.function.Predicate<Animal> hasName =
    a -> a.name() != null;

java.util.function.Predicate<Dog> dogHasName =
    dog -> dog.name() != null;

java.util.function.Predicate<Dog> both =
    dogHasName.and(hasName);
~~~

`Predicate.and` takes **`Predicate<? super T>`** because it passes `T` into the second predicate. **`Consumer<T>.andThen(Consumer<? super T>)** and **`Comparator<T>.thenComparing(Comparator<? super T>)`** work symmetrically.

### 9.4. When don't generics need wildcards?

Not every signature benefits from **`? super` / `? extends`**. Private helpers with fixed types are often clearer without wildcards. Use wildcards where **callers genuinely benefit from subtype flexibility**, not blindly on every parameter.

## 10. Parametric Polymorphism: How Far Does Genericity Go?

### 10.1. Generic functions know nothing intrinsic about `T`

Consider:

~~~typescript
function identity<T>(value: T): T {
  return value;
}

console.log(identity(5));      // 5
console.log(identity("hello")); // hello
~~~

`identity` neither knows nor cares whether `T` is a number, string, or object. It can perform only operations **permitted by `T`'s type bounds**.

### 10.2. Generic constraints unlock concrete operations

~~~typescript
function getName<T extends { name: string }>(
  value: T
): string {
  return value.name;
}

console.log(getName({ name: "Milo", breed: "Shiba" }));
// Milo

// Invalid because name is missing:
// getName({ breed: "Shiba" });
~~~

Constraint **`T extends {name:string}`** restricts inputs to objects carrying `name`. This is an **intentional trade-off**: narrower applicability in exchange for concrete property access.

### 10.3. "Generic" does not mean "every operation works on every value"

Consider:

~~~typescript
function bigger<T>(left: T, right: T): T {
  // Cannot invent a meaningful comparison for arbitrary T.
  return left;
}
~~~

You cannot conjure a universal domain ordering out of **`T`** alone for numbers, money, strings, dates, and records. Pass a **comparator**:

~~~typescript
type Compare<T> = (a: T, b: T) => number;

function maximum<T>(
  left: T,
  right: T,
  compare: Compare<T>
): T {
  return compare(left, right) >= 0
    ? left
    : right;
}

const max = maximum(5, 10, (a, b) => a - b);
console.log(max); // 10
~~~

This **generic higher-order function** coordinates choosing the winner while the caller supplies **domain comparison rules for `T`**.

### 10.4. Free theorems and limits of type-only inference

In an idealized type system with **strong parametricity**, a pure, total function **`∀T. T → T`** lacking special primitives cannot fabricate a new `T` or inspect fields—forcing it to **return its argument**.

However, **real-world TypeScript and Java are not pure parametric calculi**:

- **Exceptions, non-termination**, and side effects exist.
- Casts, unchecked casts, **`any`**, reflection, and `instanceof` exist.
- **`null`, `undefined`**, constraints, and runtime hooks exist.
- Functions can read globals or run I/O regardless of `<T>`.

Thus generic signatures **suggest useful behavioral invariants**, rather than proving implementations obey them unconditionally.

### 10.5. Generic functions can still perform side effects

~~~typescript
function logAndReturn<T>(value: T): T {
  console.log("received");
  return value;
}
~~~

Its signature matches `identity`, yet it writes to the console. **`T → T`** tracks no effects.

### 10.6. Type arguments are not runtime values

~~~typescript
function repeat<T>(value: T, count: number): T[] {
  return Array.from({ length: count }, () => value);
}
~~~

At JavaScript runtime, **`T` is completely erased**; `T` cannot synthesize a validator or constructor. To parse JSON into `T`, accept a runtime **`decoder`**:

~~~typescript
type Decoder<T> = (raw: unknown) => T;

function decodeAll<T>(
  values: ReadonlyArray<unknown>,
  decode: Decoder<T>
): T[] {
  return values.map(decode);
}
~~~

`decodeAll` handles generic orchestration while concrete decoders validate each value.

## 11. Read-Write Data Structures: Why Invariance Applies

### 11.1. Producer covariance

In strict TypeScript, a read-only producer exposing `T` via a function property is covariant:

~~~typescript
type Source<T> = Readonly<{
  get: () => T;
}>;

type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;

const dogSource: Source<Dog> = {
  get: () => ({ name: "Milo", breed: "Shiba" })
};

const animalSource: Source<Animal> = dogSource;
~~~

`animalSource` only reads an `Animal`, so getting a `Dog` suffices. Allowing writes reverses the picture.

### 11.2. Consumer contravariance

~~~typescript
type Sink<T> = Readonly<{
  accept: (value: T) => void;
}>;

const animalSink: Sink<Animal> = {
  accept: animal => console.log(animal.name)
};

const dogSink: Sink<Dog> = animalSink;
~~~

`Sink<Animal>` handles `Dog`, so it substitutes into `Sink<Dog>`. **Function-valued properties** avoid method-signature bivariance.

### 11.3. A read-write `Cell<T>`

~~~typescript
type Cell<T> = Readonly<{
  get: () => T;
  set: (value: T) => void;
}>;
~~~

`T` appears both in **`get`'s return position (covariant)** and **`set`'s parameter position (contravariant)**. Satisfying both simultaneously forces `Cell<T>` to be invariant under strict function-property checks—neither `Cell<Dog> -> Cell<Animal>` nor `Cell<Animal> -> Cell<Dog>` is sound.

Treating `Cell<Dog>` as `Cell<Animal>` lets someone write a non-`Dog` `Animal`. Treating `Cell<Animal>` as `Cell<Dog>` lets someone read an `Animal` lacking `breed`. Both fail.

### 11.4. Java `List<T>` also both produces and consumes `T`

~~~java
java.util.List<Dog> dogs =
    new java.util.ArrayList<Dog>();

// Disallowed in Java:
// java.util.List<Animal> animals = dogs;
~~~

Because `List` supports both `get` and `add`, Java keeps it invariant and lets callers specify **`? extends Animal`** for reads or **`? super Dog`** for writes.

### 11.5. `ReadonlyArray` and limits of `readonly`

TypeScript lets **`ReadonlyArray<Dog>`** substitute for **`ReadonlyArray<Animal>`**, since read-only views forbid pushing non-`Dog` `Animal`s:

~~~typescript
const dogs: ReadonlyArray<Dog> = [
  { name: "Milo", breed: "Shiba" }
];

const animals: ReadonlyArray<Animal> = dogs;
console.log(animals[0].name); // Milo
~~~

Still, `ReadonlyArray` is a **compile-time check**—it does not clone or freeze objects at runtime. Mutations can still happen through another mutable alias. Distinguish **read-only views**, **value immutability**, and **consistent snapshots**.

### 11.6. Beware mutable `Array<T>` covariance in TypeScript

TypeScript favors pragmatism with a few intentional unsound corners. In particular, **`Array` assignment covariance** lets mutable aliases break type assumptions:

~~~typescript
const dogsMutable: Dog[] = [
  { name: "Milo", breed: "Shiba" }
];

// Illustration of pragmatic Array covariance loophole:
const animalsAlias: Animal[] = dogsMutable;
animalsAlias.push({ name: "Turtle" });

// Reading back as Dog, the second element lacks breed:
// dogsMutable[1].breed.toUpperCase(); // Runtime error!
~~~

Therefore **never assume compiler acceptance guarantees mutation safety**. Prefer **`ReadonlyArray<T>`** and clear ownership whenever mutation is unneeded; when mutating, never alias one array across incompatible subtype views.

### 11.7. Invariance is protection, not a flaw

Containers supporting reads and writes over `T` enforce invariance to **preserve container invariants**. Rejecting unsafe assignments is not "lack of generality"—it prevents silent data corruption. Split **`ReadOnlyView`**, **`Writer`**, and **`MutableCell`** when roles differ.

## 12. Special Types: Unions, `unknown`, `never`, and `null`

### 12.1. Unions widen the input domain

In TypeScript:

~~~typescript
type Identifier = string | number;

const identifierToText =
  (id: Identifier): string => String(id);

const stringToText =
  (id: string): string => id.toUpperCase();

const acceptsOnlyStrings: (id: string) => string =
  identifierToText; // Safe: handler also supports numbers.

// Unsafe in reverse:
// const acceptsIdentifiers: (id: Identifier) => string =
//   stringToText;
~~~

**`string <: string | number`**, so a function accepting **`string | number`** substitutes wherever only `string` is sent—contravariance via union types.

### 12.2. `unknown` and `any` are fundamentally different

~~~typescript
function stringifyUnknown(value: unknown): string {
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);
  return "unsupported";
}
~~~

**`unknown`** accepts anything yet demands runtime narrowing before accessing members. **`any`** turns off type checking altogether. For JSON inputs, always use **`unknown` + decoder** rather than **`any`**.

### 12.3. `never` is the uninhabited type

~~~typescript
function fail(message: string): never {
  throw new Error(message);
}
~~~

A function returning `never` **never completes normally with a value**: it throws or loops forever. Because `never` produces no ill-typed return value, `() => never` fits return positions expecting `() => Animal`—though that **never promises a successful `Animal` return**.

### 12.4. `strictNullChecks` isolates missing values

~~~typescript
function uppercaseName(
  name: string | null
): string {
  if (name === null) {
    throw new Error("Missing name");
  }
  return name.toUpperCase();
}
~~~

A callback expecting **`string`** cannot safely handle **`string | null`** inputs. Conversely, a callback handling `string | null` handles `string` safely.

### 12.5. Type guards differ from ordinary predicates

~~~typescript
function isDog(value: Animal): value is Dog {
  return "breed" in value &&
    typeof (value as Dog).breed === "string";
}
~~~

This is a **type predicate**: when `true`, the compiler narrows `Animal` to `Dog`. Remember that **hand-written type guards can have bugs**, and TypeScript does not verify their logic guarantees all `Dog` invariants. Validate shapes and domain rules thoroughly on untrusted data.

Generic combinators typed `(T) => boolean` drop **`value is S`** narrowing metadata unless explicitly overloaded and tested.

### 12.6. Optional and overloaded functions add practical edge cases

TypeScript supports optional parameters, overloads, generic function values, and rest args—each carrying compatibility nuances beyond single-parameter variance. Never look solely at **first and last types** without checking arity, optionality, and overload resolution.

## 13. Java Type Erasure and Runtime Limits of Generic Types

### 13.1. Generic type arguments are erased at runtime

Java implements most generics via **type erasure**:

~~~java
java.util.List<String> names =
    new java.util.ArrayList<String>();
java.util.List<Integer> numbers =
    new java.util.ArrayList<Integer>();

System.out.println(
    names.getClass() == numbers.getClass()
); // true when both are ArrayList.
~~~

**`ArrayList<String>`** and **`ArrayList<Integer>`** share the exact same runtime `ArrayList` class. `getClass()` cannot recover the element type argument.

### 13.2. `instanceof` cannot check specific generic arguments

~~~java
Object raw = java.util.Arrays.asList("a", "b");

if (raw instanceof java.util.List<?>) {
    System.out.println("It is a List");
}

// Invalid:
// if (raw instanceof java.util.List<String>) { ... }
~~~

**`List<?>`** checks only that the object is a `List`, **not that every element is a `String`**. When parsing JSON or message payloads, validate each element via a proper decoder.

### 13.3. Why can't you call `new T()`?

~~~java
// Invalid for non-reified generic T:
// static <T> T create() {
//     return new T();
// }
~~~

There is no universal runtime constructor for `T`. Pass a **factory / `Supplier<T>`**:

~~~java
static <T> T make(
        java.util.function.Supplier<? extends T> factory) {
    return java.util.Objects.requireNonNull(
        factory, "factory"
    ).get();
}
~~~

Generic `make` merely coordinates **calling the provided supplier**; it still knows nothing about constructing arbitrary `T`s and cannot prevent factories from throwing or running I/O.

### 13.4. `Class<T>` helps only partially

~~~java
static <T> T checkedCast(
        Object value, Class<T> clazz) {
    return clazz.cast(value);
}

String text = checkedCast("abc", String.class);
~~~

**`Class<T>`** gives a runtime type token for reifiable types like `String`. Yet **`List<String>`** has no simple `Class<List<String>>` token that validates elements. Generic JSON deserialization requires structural type descriptors or library decoders.

### 13.5. Raw types and unchecked casts destroy guarantees

~~~java
java.util.List<String> names =
    new java.util.ArrayList<String>();

// Deliberately unsafe code; DO NOT use:
// java.util.List raw = names;
// raw.add(Integer.valueOf(42));
// String first = names.get(0); // ClassCastException.
~~~

Raw types or casts silence compiler errors without converting runtime objects. **Never suppress variance errors with unchecked casts** unless you have proven the data invariant independently.

### 13.6. Generic collections and primitive types

Java generic parameters must be reference types, not primitives like `int` or `long`:

~~~java
java.util.function.Function<Integer, Integer> boxed =
    value -> value + 1;

java.util.function.IntUnaryOperator primitive =
    value -> value + 1;
~~~

**`IntUnaryOperator`**, **`LongPredicate`**, **`ToLongFunction<T>`**, and primitive streams avoid boxing overhead where needed. Still, never assume every generic call is slow—JIT optimization, workload, allocation, and external costs determine real latency.

### 13.7. Model types first, benchmark second

A **`Function<? super T, ? extends R>`** API is clean and general. If profiling later identifies boxing or callbacks as a bottleneck, introduce primitive specialization **backed by measurement** rather than sacrificing type safety prematurely.

## 14. Function Types Do Not Fully Capture Errors, Effects, or Concurrency

### 14.1. Two functions with identical types but different behaviors

~~~typescript
type Price = (subtotal: number) => number;

const pureTax: Price =
  subtotal => Math.floor(subtotal * 0.1);

const timeDependent: Price = subtotal =>
  subtotal + new Date().getSeconds();
~~~

Both have type **`number → number`**, yet `timeDependent` reads the clock and is non-deterministic. For reproducibility, pass a **captured timestamp** explicitly.

### 14.2. Plain return types hide expected failures

~~~typescript
function parseQuantity(raw: string): number {
  const quantity = Number(raw);
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }
  return quantity;
}
~~~

**`(string) => number`** hides that exceptions may be thrown. When input errors are expected outcomes, model failure with **`Result`**:

~~~typescript
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function parseQuantityResult(
  raw: string
): Result<number, string> {
  const quantity = Number(raw);
  if (!/^[0-9]+$/.test(raw) ||
      !Number.isSafeInteger(quantity) ||
      quantity <= 0) {
    return {
      ok: false,
      error: "Quantity must be a positive integer"
    };
  }
  return { ok: true, value: quantity };
}
~~~

Returning **`Result<number,string>`** surfaces failure in the type signature. Even so, bugs or unexpected exceptions remain possible; `Result` is a convention, not an absolute shield.

### 14.3. Async changes return types without guaranteeing business reliability

~~~typescript
type LoadAnimal =
  (id: string) => Promise<Animal>;

type LoadDog =
  (id: string) => Promise<Dog>;
~~~

`Promise<Dog>` works wherever `Promise<Animal>` is read as `Animal`. Yet **`Promise` does not automatically handle timeouts, cancellation, retries, or idempotency**—those belong to orchestration and gateway policies.

### 14.4. Callback variance says nothing about thread safety

Java accepts **`Consumer<? super Dog>`**, yet the passed consumer might mutate a shared unsynchronized `ArrayList`. Wildcards specify **accepted inputs**, not parallel-stream thread safety.

### 14.5. Generic functions do not inspect untrusted origins

An HTTP API might receive:

~~~json
{
  "name": "Milo",
  "breed": 123
}
~~~

Annotating a variable `Dog` in TypeScript does not coerce `123` into a string, nor do Java generics validate JSON automatically. Boundaries must check **shape, types, value domains, and trust** before passing values into `Dog`-accepting functions.

### 14.6. Type correctness differs from business correctness

A function **`(Order) → Money`** can round tax wrongly, apply expired prices, or mix currencies while remaining 100% type-valid. Separate assurance layers:

| Assurance layer | Question |
| --- | --- |
| Type compatibility | Do arguments and return values match expected types? |
| Domain invariants | Are amounts, timestamps, and states valid? |
| Effect discipline | Do external reads/writes happen only at authorized boundaries? |
| Consistency | Are snapshots, revisions, and concurrency aligned? |
| Runtime correctness | Does code avoid crashing or timing out on real inputs? |
| Business rules | Does the algorithm implement approved business policy? |

Never treat static typing as a rival to runtime validation; they catch **different classes of bugs** and complement each other.

## 15. Business Example: Data and Function Requirements

Suppose an application manages animals at a care center. An API takes a list of `Dog`s and runs varied checks and transformations:

- **A general `Animal` rule:** verify `name` is non-empty.
- **A `Dog`-specific rule:** verify `breed` is on the supported list.
- **A general formatter:** format `Animal` to a display string.
- **A specialized factory:** construct a `Dog`.

Our design goal is determining **which callbacks fit directly into the pipeline** without casts, and when a rule truly cannot generalize.

### 15.1. Type compatibility is not domain sufficiency

A function taking `Animal` can access only `Animal` fields. It fits `Dog` **at the type level**, yet if business rules demand validating `breed` to price a service, passing an `Animal` rule that checks only `name` does not fulfill the `breed` requirement.

### 15.2. Data flow in the pipeline

~~~mermaid
flowchart TD
    I["List Dog"] --> F["filter: Predicate Animal or Predicate Dog"]
    F --> M["map: Function Animal → Dog"]
    M --> D["display: Function Animal → String"]
    D --> O["List String"]
~~~

This pipeline works because **`Dog` is an `Animal`** and `Animal`-accepting callbacks handle `Dog`s. However, a callback requiring `Dog` fields cannot run over a heterogeneous `List<Animal>`.

### 15.3. Input validation boundary

Before constructing `Dog`, incoming JSON must be validated: `name` and `breed` must be non-empty strings (and valid breeds if restricted by an enum). Those checks stem from **decoders and domain validation**, not generic variance.

### 15.4. Good modeling avoids deep inheritance hierarchies

We used `Animal`/`Dog` to explain subtyping. In real domains, **sum types and composition** often outperform deep inheritance trees. Variance matters equally across **unions/discriminated unions, interfaces, read-only views, and callback types**—inheritance is not required.

## 16. Standalone TypeScript Program: Verifying Variance Directions

Save the code below as **`FunctionVarianceDemo.ts`** inside a **`strict`** TypeScript project. It uses only standard library features and `console`. Unsafe assignments are **commented out** so the file type-checks cleanly; uncomment them **one by one** to observe compiler diagnostics locally.

~~~typescript
type Animal = Readonly<{
  name: string;
}>;

type Dog = Readonly<{
  name: string;
  breed: string;
}>;

type Predicate<T> = (value: T) => boolean;
type Transformer<A, B> = (value: A) => B;
type Handler<T> = (value: T) => void;
type Factory<T> = () => T;

function decodeDog(raw: unknown): Dog {
  if (raw === null || typeof raw !== "object") {
    throw new Error("Dog must be an object");
  }
  const object = raw as Record<string, unknown>;
  if (typeof object.name !== "string" ||
      object.name.trim().length === 0 ||
      typeof object.breed !== "string" ||
      object.breed.trim().length === 0) {
    throw new Error("Dog requires valid name and breed");
  }
  return Object.freeze({
    name: object.name,
    breed: object.breed
  });
}

function filterValues<T>(
  values: ReadonlyArray<T>,
  predicate: Predicate<T>
): T[] {
  return values.filter(predicate);
}

function mapValues<T, R>(
  values: ReadonlyArray<T>,
  transform: Transformer<T, R>
): R[] {
  return values.map(transform);
}

function assertEqual(
  description: string,
  actual: string | number,
  expected: string | number
): void {
  if (actual !== expected) {
    throw new Error(
      description + ": expected " + expected +
      ", got " + actual
    );
  }
}

function main(): void {
  const dogs: ReadonlyArray<Dog> = [
    decodeDog({ name: "Milo", breed: "Shiba" }),
    decodeDog({ name: "Luna", breed: "Husky" }),
    decodeDog({ name: "Bao", breed: "Shiba" })
  ];

  // 1. Accept wider: Predicate<Animal> handles Dog.
  const hasName: Predicate<Animal> =
    animal => animal.name.trim().length > 0;
  const shiba: Predicate<Dog> =
    dog => dog.breed === "Shiba";

  const testAnyDog: Predicate<Dog> = hasName;
  assertEqual("Consumer contravariance",
    Number(testAnyDog(dogs[0])), 1);

  // 2. Cannot apply a Dog-only rule to every Animal.
  // const forAllAnimals: Predicate<Animal> = shiba;

  const namedDogs = filterValues(dogs, hasName);
  const shibaDogs = filterValues(dogs, shiba);
  assertEqual("Filter name", namedDogs.length, 3);
  assertEqual("Filter Shiba", shibaDogs.length, 2);

  // 3. Return narrower: Factory<Dog> fits where Animal is expected.
  const makeDog: Factory<Dog> =
    () => decodeDog({ name: "Kai", breed: "Shiba" });
  const makeAnimal: Factory<Animal> = makeDog;
  assertEqual("Producer covariance",
    makeAnimal().name, "Kai");

  // 4. A function taking Animal and returning Dog satisfies
  //    a Dog -> Animal slot.
  const animalToDog: Transformer<Animal, Dog> =
    animal => decodeDog({
      name: animal.name,
      breed: "Unspecified"
    });

  const dogToAnimal: Transformer<Dog, Animal> =
    animalToDog;
  assertEqual("Input/output variance",
    dogToAnimal(dogs[0]).name, "Milo");

  // 5. An Animal handler works cleanly for Dog.
  const describeAnimal: Handler<Animal> =
    animal => console.log("Name:", animal.name);
  const describeDog: Handler<Dog> = describeAnimal;
  describeDog(dogs[0]);

  // 6. Mapping and read-only subtype views.
  const dogLabels = mapValues(
    dogs,
    (animal: Animal) => animal.name
  );
  assertEqual("Map label", dogLabels[0], "Milo");

  const animalsView: ReadonlyArray<Animal> = dogs;
  assertEqual("Readonly covariance",
    animalsView.length, 3);

  // Unsafe under strict function-property checks:
  // const handlerOnlyDog: Handler<Dog> =
  //   dog => console.log(dog.breed);
  // const handlerAllAnimal: Handler<Animal> = handlerOnlyDog;

  // 7. Verify source remains untouched after calls.
  assertEqual("Original data unchanged",
    dogs[0].breed, "Shiba");

  console.log("PASS: function variance (TypeScript strict)");
}

main();
~~~

### 16.1. Why test both directions?

The program supplies **`Predicate<Animal>` where `Predicate<Dog>` is expected** to demonstrate contravariance, and **`Factory<Dog>` where `Factory<Animal>` is expected** to demonstrate covariance. `Transformer` exercises both directions simultaneously.

### 16.2. Why comment out ill-typed lines?

Educational examples should show **what the compiler rejects**, yet standalone demos must compile cleanly out of the box. Commented invalid assignments let learners uncomment **one line at a time** under strict mode to inspect diagnostics.

### 16.3. TypeScript types do not replace decoders

**`decodeDog(raw: unknown)`** checks runtime properties before building a shallowly frozen object. Writing **`raw as Dog`** directly would let invalid JSON slip in. The internal assertion only assists field lookup after confirming `raw` is a non-null object; **correctness comes from runtime checks**, not casts.

### 16.4. Never synthesize dummy `Dog` breeds in real domains

`animalToDog` fills `breed: "Unspecified"` merely to illustrate function type variance. In production, if `breed` is missing, **return `Result`/`Option` or enforce a missing-data policy** rather than fabricating fake `"Unspecified"` domain values.

### 16.5. Static types do not prove runtime immutability

`ReadonlyArray` and `Readonly` constrain writes statically without creating deep immutability or transactional snapshots. Here `Object.freeze` guards shallow fields; nested graphs require explicit copy/freeze ownership protocols.

## 17. Standalone Java 8 Program: Wildcards and Higher-Order Functions

Place the code below in **`FunctionVarianceJavaDemo.java`** to run on Java 8 or newer without external dependencies. It avoids `record`, `sealed`, and `Predicate.not` for strict Java 8 compatibility.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

public final class FunctionVarianceJavaDemo {
    private FunctionVarianceJavaDemo() { }

    interface Animal {
        String name();
    }

    static final class Dog implements Animal {
        private final String name;
        private final String breed;

        Dog(String name, String breed) {
            if (name == null || name.trim().isEmpty() ||
                breed == null || breed.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Name and breed are required"
                );
            }
            this.name = name;
            this.breed = breed;
        }

        @Override
        public String name() {
            return name;
        }

        String breed() {
            return breed;
        }
    }

    static <T> List<T> filterValues(
            List<T> input,
            Predicate<? super T> accepted) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(accepted, "accepted");
        List<T> result = new ArrayList<T>();
        for (T value : input) {
            if (accepted.test(value)) {
                result.add(value);
            }
        }
        return result;
    }

    static <T, R> List<R> mapValues(
            List<T> input,
            Function<? super T, ? extends R> transform) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(transform, "transform");
        List<R> result = new ArrayList<R>();
        for (T value : input) {
            result.add(transform.apply(value));
        }
        return result;
    }

    static <T> T create(
            Supplier<? extends T> factory) {
        return Objects.requireNonNull(
            factory, "factory"
        ).get();
    }

    static void assertEqual(
            String what, Object actual, Object expected) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(
                what + ": expected " + expected +
                ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        List<Dog> dogs = Arrays.asList(
            new Dog("Milo", "Shiba"),
            new Dog("Luna", "Husky"),
            new Dog("Bao", "Shiba")
        );

        // 1. Predicate<Animal> handles Dog.
        Predicate<Animal> hasName =
            animal -> !animal.name().trim().isEmpty();
        Predicate<Dog> isShiba =
            dog -> "Shiba".equals(dog.breed());

        Predicate<? super Dog> dogNameRule = hasName;
        assertEqual("Contravariant input",
            dogNameRule.test(dogs.get(0)), true);

        List<Dog> named = filterValues(dogs, hasName);
        List<Dog> shibas = filterValues(dogs, isShiba);
        assertEqual("Filter by supertype", named.size(), 3);
        assertEqual("Filter specific", shibas.size(), 2);

        // 2. Supplier<Dog> works where Animal is needed.
        Supplier<Dog> dogFactory =
            () -> new Dog("Kai", "Shiba");
        Supplier<? extends Animal> animalFactory =
            dogFactory;
        Animal created = create(animalFactory);
        assertEqual("Covariant output", created.name(), "Kai");

        // 3. Function<Animal,Dog> satisfies wildcard accepting Dog
        //    and returning Animal.
        Function<Animal, Dog> remake =
            animal -> new Dog(animal.name(), "Unspecified");

        Function<? super Dog, ? extends Animal> adapted =
            remake;
        Animal transformed = adapted.apply(dogs.get(0));
        assertEqual("Input/output variance",
            transformed.name(), "Milo");

        List<Animal> mapped =
            FunctionVarianceJavaDemo
                .<Dog, Animal>mapValues(dogs, remake);
        assertEqual("Map list", mapped.size(), 3);

        // 4. Consumer<Animal> accepts Dog.
        Consumer<Animal> printName =
            animal -> System.out.println(animal.name());
        Consumer<? super Dog> printDog = printName;
        printDog.accept(dogs.get(0)); // Milo

        // 5. Java generic List is invariant, yet an
        //    upper-bounded view reads Animal safely.
        List<? extends Animal> animalsView = dogs;
        assertEqual(
            "Read upper bound",
            animalsView.get(1).name(), "Luna"
        );

        // 6. Function.andThen applies wildcard for after.
        Function<Dog, Dog> trim = dog ->
            new Dog(dog.name().trim(), dog.breed());
        Function<Animal, String> animalName =
            Animal::name;

        Function<Dog, String> label =
            trim.andThen(animalName);
        assertEqual("andThen", label.apply(dogs.get(0)),
            "Milo");

        Function<Dog, String> labelViaCompose =
            animalName.compose(trim);
        assertEqual("compose",
            labelViaCompose.apply(dogs.get(1)), "Luna");

        // Intentionally invalid due to Java invariance:
        // Function<Dog, Animal> direct = remake;
        // List<Animal> invalid = dogs;

        System.out.println("PASS: Java function variance");
    }
}
~~~

### 17.1. What demonstrates contravariance?

**`filterValues`** uses **`Predicate<? super T>`**. When `T = Dog`, it accepts `Predicate<Animal>` because that predicate handles every `Dog`. Similarly, **`Consumer<? super Dog>`** accepts `Consumer<Animal>`.

### 17.2. What demonstrates covariance?

**`Supplier<? extends Animal>`** accepts `Supplier<Dog>` because every produced `Dog` works as an `Animal`. Outputs from **`? extends R`** mappers safely populate `List<R>`.

### 17.3. Why not assign `Function<Animal,Dog>` directly?

Type arguments on Java's **`Function<T,R>`** are invariant across direct reference assignments. Flexible consumers must declare **bounded wildcards in method signatures** or provide clean adapters—never unchecked casts.

### 17.4. Why keep `filterValues` and `mapValues` distinct?

**`filterValues`** preserves element type `T`, whereas **`mapValues`** converts `T` into `R`. Merging everything into an `Object`-returning Swiss-army HOF loses static type precision. Generic abstractions work best with **clear boundaries and purpose-specific operations**.

### 17.5. Scaling up without sacrificing correctness

In production, handle null/throwing callbacks, empty-collection semantics, mutable elements, and resource bounds. Streams (`Stream.filter`/`map`) or loops work equally well; callback variance does not mandate one traversal style.

## 18. API Design: Where Should Code Be Generic?

### 18.1. A defensible decision order

When designing a function-accepting API, ask in sequence:

1. **What values does the caller pass in?** If `Dog`, the callback must handle every `Dog` the API may provide.
2. **What output guarantee does the caller need?** If `Animal`, returning `Dog` or any subtype works.
3. **Are there genuinely multiple data types/variants?** If not, a specialized domain function reads better.
4. **Is mutation required?** For read-only access use `ReadonlyArray`/`? extends`; for writes separate consumers and producers.
5. **Are there domain rules?** Supply constraints, type guards, comparators, or policy objects—not bare `T`.
6. **Does input come from external sources?** Decode and validate before trusting static types.
7. **Are side effects involved?** Clarify execution boundaries, errors, async lifecycles, retries, and concurrency.

Never start by maximizing type parameters and wildcards.

### 18.2. Three common API archetypes

| Need | TypeScript | Java | Trade-off |
| --- | --- | --- | --- |
| Read-only subtype sequence | `ReadonlyArray<Animal>` | `List<? extends Animal>` | Cannot push/add elements freely |
| Pass `Dog` into callback | `(dog: Dog) => void`, accepts `Animal` handler | `Consumer<? super Dog>` | Callback cannot demand narrower types |
| Obtain `Animal` from factory | `() => Animal`, accepts `Dog` factory | `Supplier<? extends Animal>` | Output must satisfy `Animal` |
| Transform `Dog` to `Animal` | `(Dog) => Animal`, accepts `(Animal) => Dog` under strict | `Function<? super Dog, ? extends Animal>` | Both directions must align |
| Read-write container over `T` | `Cell<T>` with `get`/`set` | `List<T>` or mutable interface | Normally invariant |
| Compose two functions | `compose<A,B,C>` | `Function.compose`/`andThen` | Intermediate types must align |

### 18.3. When is a less generic API preferable?

~~~typescript
function findShiba(
  dogs: ReadonlyArray<Dog>
): Dog[] {
  return dogs.filter(dog => dog.breed === "Shiba");
}
~~~

If the app simply searches `Dog`s by breed, a **focused, clearly named function** is ideal. Avoid building an overengineered `find<T,P,R>` framework when readers only need to understand one straightforward filter.

### 18.4. Decouple strategy from data without hiding mandatory checks

A HOF accepting `Predicate<Animal>` reuses name validation cleanly. Yet if business policy **mandates checking `Dog`'s `breed`**, passing an `Animal` predicate that only checks `name` **is domain-incomplete** despite being type-valid. Compose a `Dog`-specific check as well:

~~~typescript
const hasName = (a: Animal) => a.name.trim().length > 0;
const hasBreed = (d: Dog) => d.breed.trim().length > 0;

const validDog = (dog: Dog) =>
  hasName(dog) && hasBreed(dog);
~~~

**Type validity of callbacks** enables reuse; **policy completeness** comes from specifications and tests.

### 18.5. Generic constraints vs. passing behavior

When an operation merely reads a field like `name`, a constraint **`T extends {name:string}`** works well. When ordering varies by domain, pass **`Compare<T>`** / `Comparator<T>` as behavior:

~~~typescript
type Compare<T> = (a: T, b: T) => number;

function sortedCopy<T>(
  values: ReadonlyArray<T>,
  compare: Compare<T>
): T[] {
  return [...values].sort(compare);
}
~~~

`sortedCopy` does not know how to order `T` and **does not need to**. Callers pick ordering by name, breed, or priority. Note that JavaScript's `Array.sort` mutates in place, so the function **copies the array** first and expects a consistent pure comparator.

### 18.6. `readonly` does not guarantee thread/concurrent safety

Data viewed through `ReadonlyArray` while another task holds a mutable alias can change mid-execution. Likewise, Java's **`List<? extends Animal>`** does not protect inner mutable `Animal` instances from concurrent edits. Consistent decisions require proper **snapshots and ownership protocols**.

### 18.7. Should output types model errors explicitly?

If parsing a `Dog` can fail due to missing `breed`, typing it as **`Animal → Dog`** falsely implies conversion always succeeds. Be honest in the signature:

~~~typescript
type ParseDog =
  (raw: unknown) => Result<Dog, string>;
~~~

For async I/O operations, use **`Promise<Result<Dog,E>>`**. Including `Result` or `Promise` strengthens the contract rather than diminishing generality.

### 18.8. Quick design checklist table

| Question | If yes | Recommendation |
| --- | --- | --- |
| Should callback accept multiple subtypes? | Yes | Accept wider types via contravariance or `? super` |
| Does caller only need a supertype output? | Yes | Allow narrower outputs via covariance or `? extends` |
| Does container both read and write? | Yes | Expect invariance; split reader/writer interfaces if needed |
| Does logic access specific properties? | Yes | Use generic constraints or type guards |
| Do inputs arrive as JSON? | Yes | Use `unknown` + decoder, never raw casts |
| Are effects hard to control? | Yes | Separate shell/core, `Result`, lifecycles, and concurrency |
| Only one rule varies? | Yes | Use a clear HOF signature without framework bloat |
| Need runtime type inspection? | Yes | Pass explicit type tokens/decoders; mind erasure |

## 19. Type Testing and Anti-Patterns to Recognize

### 19.1. Test both accepted and rejected assignments

In strict TypeScript, compile-time type tests can use **`@ts-expect-error`** on intentionally invalid assignments:

~~~typescript
type Animal = { name: string };
type Dog = Animal & { breed: string };
type Handler<T> = (value: T) => void;

const anyAnimal: Handler<Animal> = a => {
  console.log(a.name);
};
const onlyDog: Handler<Dog> = d => {
  console.log(d.breed);
};

const safe: Handler<Dog> = anyAnimal;

// @ts-expect-error: Dog handler cannot accept arbitrary Animals.
const unsafe: Handler<Animal> = onlyDog;
~~~

**`@ts-expect-error`** asserts that TypeScript reports a type error on the following line—if that error ever disappears, the directive itself fails compilation, safeguarding variance contracts.

### 19.2. Do not confuse compile-time checks with runtime tests

Valid type assignment does not prove callback bodies work properly. Also test:

- Passing **concrete subtypes** and asserting exact outputs.
- Passing malformed payloads at **boundaries**, verifying decoder rejections.
- Asserting **input collections stay unmutated** when immutability is promised.
- Edge cases: **`null`, `undefined`, out-of-range numbers, empty strings**.
- Both **expected `Result` failures and `Promise` rejections**.
- Synchronization and ownership under **concurrent/parallel runs**, not merely single-threaded unit tests.

### 19.3. Properties worth verifying

Assuming **pure, total, type-compatible functions**:

1. **Identity:** `compose(identity,f)(x)` equals `f(x)`.
2. **Associativity:** `compose(h,compose(g,f))(x)` equals `compose(compose(h,g),f)(x)`.
3. **Map identity:** `map(values,identity)` returns elements equal to `values`.
4. **Map composition:** `map(map(values,f),g)` matches `map(values,compose(g,f))`.
5. **Supertype filtering:** filtering `Dog`s via `Predicate<Animal>` inspects only promised `Animal` fields.
6. **Non-mutation:** `map`/`filter` never mutate input collections per contract.
7. **Factories:** `Supplier<Dog>` used as `Supplier<Animal>` always produces a valid `Animal` on normal return.

Remember the **preconditions**: no state-mutating side effects, stable inputs, safe arithmetic, and no unexpected throws. Property tests never replace JSON validation or authorization checks.

### 19.4. Anti-pattern: assuming `Function<Dog,R>` handles `Animal`

~~~java
java.util.function.Function<Dog, String> breed =
    Dog::breed;

// Invalid:
// java.util.function.Function<Animal, String> f = breed;
~~~

A function reading `breed` cannot take an `Animal` lacking `breed`. Use type guards, runtime type checks, or widen the input contract properly.

### 19.5. Anti-pattern: casting `Function` to defeat Java invariance

Never use raw `Function` or unchecked casts to force **`Function<Animal,Dog>`** into **`Function<Dog,Animal>`**. Express flexibility cleanly with **wildcard API signatures** or tested adapters.

### 19.6. Anti-pattern: applying PECS backwards

~~~java
// Mis-specified parameter:
// static void check(Dog dog, Predicate<? extends Dog> p)
//     { p.test(dog); }
~~~

`Predicate<? extends Dog>` could be `Predicate<SomeSpecialDog>` expecting fields plain `Dog` lacks. Methods **passing `Dog` into a predicate** need **`Predicate<? super Dog>`**.

### 19.7. Anti-pattern: confusing `Supplier` output with input

A `Supplier` accepts no caller `T`—it **returns `T`**. Thus **`Supplier<? extends Animal>`** accepts a `Dog` factory; writing **`Supplier<? super Dog>`** for an API needing an `Animal` reverses the direction wrongly.

### 19.8. Anti-pattern: thinking generic types survive runtime intact

Java cannot test `instanceof List<String>`, and TypeScript interfaces vanish at JS runtime. Over the wire, **type annotations and erased generics cannot fix bad payloads**.

### 19.9. Anti-pattern: silencing errors with `any`

~~~typescript
// Unchecked boundary input:
// const unsafe: any = apiPayload;
// const dog: Dog = unsafe;
// dog.breed.toUpperCase();
~~~

`any` pacifies the compiler while leaving `breed` missing at runtime. Use **`unknown` + decoder** instead.

### 19.10. Anti-pattern: overlooking method bivariance

TypeScript permits bivariant parameter checks on method syntax for legacy reasons. When accepting callbacks from external callers, favor **function property signatures** under strict mode for tighter input checks.

### 19.11. Anti-pattern: aliasing mutable arrays across element types

Treating `Dog[]` as `Animal[]` lets writers push non-`Dog` entries. Avoid mutating shared subtype aliases; prefer **`ReadonlyArray`** for readers or defensive copies with clear ownership.

### 19.12. Anti-pattern: assuming `readonly` means deep immutability

**`Readonly<Dog>`** only guards top-level property reassignment statically; nested mutable objects or lists can still change via aliases. Pure functions must account for **ownership and nested data**.

### 19.13. Anti-pattern: trusting unchecked type guards

A `value is Dog` function could return `true` unconditionally; TypeScript trusts the author's predicate without checking it. Validate concrete shapes and invariants carefully.

### 19.14. Anti-pattern: substituting subtyping for domain validation

`Dog extends Animal` does not check whether `name` or `breed` is blank or valid. Constructors and decoders must guard domain values—even immutable objects can lock in **invalid unchangeable garbage**.

### 19.15. Anti-pattern: hiding side effects inside generic HOFs

~~~java
// Not pure if callback queries a database:
// Function<Animal, Boolean> rule = a -> gateway.allowed(a);
~~~

Even with matching types, live network calls can fail or diverge across retries. Load snapshots in the shell first when reproducible computation is needed.

### 19.16. Anti-pattern: adding pointless type parameters

If an API operates solely on `String` with zero real polymorphism, adding `<T>` and casting back to `String` hurts clarity. Genericity pays off only when **callers gain genuine safe reuse**.

### 19.17. Anti-pattern: confusing subtyping with data conversion

`Dog <: Animal` does not mean **any `Animal` converts into a `Dog`**. Constructing a `Dog` from an `Animal` requires real `breed` data or a missing-data policy—casts cannot conjure fields.

### 19.18. Anti-pattern: expecting return covariance to eliminate failures

A `Supplier<Dog>` can still throw or return `null` under loose contracts. Substituting into `Supplier<Animal>` covers **return type compatibility on normal completion**, not error-free execution.

### 19.19. Anti-pattern: trading type safety for unmeasured micro-optimizations

Benchmark boxing and callback dispatch on representative workloads first; when justified, reach for **`IntUnaryOperator`/`ToLongFunction`** rather than raw `Function` or unchecked casts.

### 19.20. Anti-pattern: mistaking function types for complete specs

**`Order → Money`** specifies neither currency, tax policy, effective timestamp, rounding rules, exceptions, nor I/O. Pair clean signatures with **domain types, invariants, `Result`/effect boundaries, and tests**.

## 20. Practice Exercises

These exercises blend **definitions, type inference, API refactoring, and spotting limits**. For TypeScript assignment checks, assume **`strict`/`strictFunctionTypes`** and the `Animal`/`Dog` definitions above; for Java, assume **Java 8+** and **`Dog implements Animal`**. Evaluate fragments in context of those declarations.

### Exercise 1 — Reading function types

Explain **`(text: string) => number`** and **`(seed: number) => (value: number) => number`**. Does calling the second function return a number immediately or another function?

### Exercise 2 — First-class functions and HOFs

Given `f: number -> string` and `g` accepting `f` as an argument, which is the higher-order function? Does having a function type prove `f` is pure?

### Exercise 3 — Basic subtyping

`Dog` has `name` and `breed`; `Animal` has only `name`. Which assignment is safe: **`Animal = Dog`** or **`Dog = Animal`**? Explain via `breed`.

### Exercise 4 — Contravariant inputs

Under strict TypeScript:

~~~typescript
type Handler<T> = (value: T) => void;
declare const handleAnimal: Handler<Animal>;
declare const handleDog: Handler<Dog>;
~~~

Which assignment is valid: **`Handler<Dog> = handleAnimal`** or **`Handler<Animal> = handleDog`**? Why?

### Exercise 5 — Covariant outputs

Given **`Factory<T> = () => T`**, which is valid: **`Factory<Animal> = Factory<Dog>`** or **`Factory<Dog> = Factory<Animal>`**?

### Exercise 6 — Input and output together

An API expects **`Dog → Animal`**. Can it accept an **`Animal → Dog`** function? Show both permissible variance directions explicitly.

### Exercise 7 — Where TypeScript checks loosely

Why can an interface method **`handle(value: T): void`** permit bivariant assignments even with `strictFunctionTypes` enabled? Show the stricter callback syntax.

### Exercise 8 — Methods vs. function properties

Contrast variance checking between:

~~~typescript
interface A<T> {
  run(value: T): void;
}
interface B<T> {
  run: (value: T) => void;
}
~~~

If an API requires callbacks safe for every `Animal`, which form is safer in strict mode?

### Exercise 9 — Java generic invariance

Why can't **`Function<Animal,Dog>`** be assigned directly to **`Function<Dog,Animal>`** in Java despite valid function subtyping? How do methods accept either flexibly?

### Exercise 10 — Java callback signature

Write a Java method signature taking **`Dog`** and a function able to receive `Dog` and return something usable as **`Animal`**, placing **`? super`** and **`? extends`** accurately.

### Exercise 11 — Java `Predicate`

A method expects **`Predicate<? super Dog>`**. Can it accept `Predicate<Animal>`? `Predicate<Object>`? Can it safely accept `Predicate<SpecialDog>`?

### Exercise 12 — Java `Supplier`

A method needs a factory producing `Animal`. Does **`Supplier<? extends Animal>`** accept `Supplier<Dog>`? Why does **`Supplier<? super Dog>`** misstate the requirement?

### Exercise 13 — PECS with `List`

Given **`List<Dog>`**, you want a method reading elements as `Animal`. Which parameter type fits? Which fits a method adding a `Dog` into a caller's collection?

### Exercise 14 — Why mutable `List` is invariant

Suppose Java let **`List<Dog>`** assign to **`List<Animal>`**. What single operation would corrupt `List<Dog>`?

### Exercise 15 — Generic mappers

Explain:

~~~java
static <T, R> List<R> mapValues(
    List<T> items,
    Function<? super T, ? extends R> mapper
)
~~~

Why **`super T`** on input and **`extends R`** on output?

### Exercise 16 — Java `compose`/`andThen`

Given **`Function<Dog,Dog> normalize`** and **`Function<Animal,String> displayName`**, are **`normalize.andThen(displayName)`** and **`displayName.compose(normalize)`** both valid? What is the conceptual result type?

### Exercise 17 — Generic constraints

Why shouldn't **`getName<T>(value:T)`** assume `value.name` exists? Write a TypeScript constraint requiring `name: string`.

### Exercise 18 — Passing comparators

You want **`maximum<T>(a,b)`** for any `T`. Why can't you assume universal comparison for all `T`? Write a signature taking `Compare<T>`.

### Exercise 19 — `ReadonlyArray` vs. mutable `Cell`

Why can **`ReadonlyArray<Dog>`** serve as **`ReadonlyArray<Animal>`**, whereas `Cell<T>` with `get():T` and `set(T)` cannot share the same covariance?

### Exercise 20 — TypeScript mutable arrays

If **`Dog[]`** is aliased as **`Animal[]`** and someone pushes a plain `Animal`, what happens when reading it back as `Dog`? How does `ReadonlyArray` help, and what are its limits?

### Exercise 21 — `unknown`, `any`, and validation

Incoming JSON has a numeric `breed` cast via **`as Dog`**. Did the compiler create a valid `Dog`? Sketch proper decoding/validation.

### Exercise 22 — `never` and errors

Can **`() => never`** satisfy **`() => Animal`** at the type level? Does that guarantee the call returns an `Animal`?

### Exercise 23 — Java type erasure

Why can't runtime code check **`instanceof List<String>`**? What extra work does JSON decoding need?

### Exercise 24 — Function types and side effects

Two callbacks both have type **`(Order) => Money`**: one is pure, the other calls a remote FX API. Does the function type distinguish them? Sketch a shell/core split.

### Exercise 25 — Bounded genericity

A developer proposes **`create<T>(): T`** with zero inputs to instantiate any `T`. Why is that impossible without extra inputs? Contrast `factory` vs. JSON `decoder` signatures.

### Exercise 26 — Capstone API design

A service holds **`Dog`**s and needs to:

- filter using both `Animal`-level and `Dog`-level predicates;
- map `Dog`s to string labels using an `Animal`-accepting function;
- forbid mutating the source list;
- reject JSON payloads lacking `breed`;
- vary check policies per request without doing I/O inside filters.

Design matching TypeScript and Java 8 signatures, explain variance directions, validation boundaries, immutability, and at least **six key tests**.

## 21. Suggested Answers and Explanations

### Exercise 1 — Reading function types

`(text:string) => number` takes a string and returns a number. `(seed:number) => (value:number) => number` takes `seed` and **returns a function** expecting `value` and returning a number. The outer call returns the inner function first:

~~~typescript
const makeAdder =
  (seed: number) => (value: number) => seed + value;

const addThree = makeAdder(3);
console.log(addThree(5)); // 8
~~~

`A → (B → C)` is curried/higher-order, distinct in call syntax from `(A,B) → C` though adaptable via helpers.

### Exercise 2 — First-class functions and HOFs

**`g`** is the HOF because it receives function value **`f`**. Taking `number` and returning `string`, `f` itself is first-order. `number → string` reveals nothing about logging, clocks, or network calls inside `f`.

### Exercise 3 — Basic subtyping

**`Animal = Dog`** is safe since every `Dog` carries `Animal`'s fields. **`Dog = Animal`** is unsafe because `Animal` may lack `breed`. Converting `Animal` to `Dog` requires **validation/type guards** or real enrichment data, never a bare cast.

### Exercise 4 — Input contravariance

Under strict TypeScript, **`Handler<Dog> = handleAnimal`** is valid because `handleAnimal` handles all `Animal`s, including `Dog`. **`Handler<Animal> = handleDog`** is invalid because callers may pass non-`Dog` `Animal`s. Inputs substitute **opposite** to data subtyping.

### Exercise 5 — Return covariance

**`Factory<Animal> = Factory<Dog>`** is valid: a `Dog` factory produces valid `Animal`s. **`Factory<Dog> = Factory<Animal>`** is invalid because callers expect `breed` on outputs.

### Exercise 6 — Input + output variance

**`Animal → Dog`** satisfies **`Dog → Animal`** under contravariant input / covariant output rules:

1. Input accepts **`Animal`**, wider than the `Dog` provided.
2. Output returns **`Dog`**, narrower than the `Animal` expected.

Strict TypeScript function types allow direct assignment; Java uses wildcards on consuming methods to achieve the same flexibility.

### Exercise 7 — Method bivariance

TypeScript historically treats **method parameter lists** bivariantly even under `strictFunctionTypes`, allowing `Dog`-only handlers to slip into `Animal` slots. Use **function-valued properties** for stricter checking:

~~~typescript
interface AnimalHandler {
  handle: (value: Animal) => void;
}
~~~

instead of `handle(value: Animal): void`. Note that method bivariance never makes unsafe runtime calls safe.

### Exercise 8 — Methods vs. function properties

`A<T>.run(value:T):void` is a method signature checked bivariantly. `B<T>.run:(value:T)=>void` is a function property checked contravariantly under `strictFunctionTypes`. Prefer **`B<Animal>`** so `Dog`-only callbacks cannot slip through silently.

### Exercise 9 — Java invariance

**`Function<Animal,Dog>`** cannot assign directly to **`Function<Dog,Animal>`** because Java generic type arguments are **invariant**. Methods consuming callbacks flexibly write:

~~~java
Function<? super Dog, ? extends Animal>
~~~

accepting `Function<Animal,Dog>` safely without raw types or casts.

### Exercise 10 — Java callback signature

~~~java
static Animal transformDog(
        Dog dog,
        java.util.function.Function<
            ? super Dog, ? extends Animal
        > transform) {
    return transform.apply(dog);
}
~~~

`? super Dog` requires accepting at least `Dog`; `? extends Animal` permits returning `Animal` or any subtype.

### Exercise 11 — `Predicate<? super Dog>`

`Predicate<Animal>` and `Predicate<Object>` are both valid since either accepts `Dog`. `Predicate<SpecialDog>` is **invalid**: it expects subtype fields ordinary `Dog`s lack. Predicates **consume** inputs, so accept `T` or supertypes.

### Exercise 12 — `Supplier<? extends Animal>`

`Supplier<Dog>` matches `Supplier<? extends Animal>` because every produced `Dog` is an `Animal`. `Supplier<? super Dog>` could yield `Object`, failing the `Animal` return promise. Outputs use `extends`.

### Exercise 13 — PECS

Reading `List<Dog>` as `Animal`:

~~~java
static void inspect(
        java.util.List<? extends Animal> source) {
    for (Animal a : source) {
        System.out.println(a.name());
    }
}
~~~

Appending `Dog` into a caller's container:

~~~java
static void append(
        java.util.List<? super Dog> target,
        Dog dog) {
    target.add(dog);
}
~~~

**Producer Extends** (`source` supplies elements); **Consumer Super** (`target` receives written `Dog`s).

### Exercise 14 — Java mutable `List` invariance

Aliasing `List<Dog>` as `List<Animal>` lets callers add **`Cat implements Animal`**. Reading that element later as `Dog` breaks invariants. Java invariance blocks that corruption.

### Exercise 15 — `mapValues` signature

**`? super T`** on input lets mappers accept `T` or broader supertypes when fed `T` values. **`? extends R`** on output lets mappers return `R` or narrower subtypes collected into `List<R>`. Flipping to `? extends T, ? super R` breaks both directions.

### Exercise 16 — `compose` and `andThen`

Both compile cleanly:

~~~java
java.util.function.Function<Dog, String> first =
    normalize.andThen(displayName);

java.util.function.Function<Dog, String> second =
    displayName.compose(normalize);
~~~

`normalize` returns `Dog` and `displayName` accepts `Animal` (`Dog`'s supertype), so the intermediate type aligns. Both yield `Dog → String`, running `normalize` before `displayName`.

### Exercise 17 — Generic constraints

Unbounded `T` carries no field guarantees. Add:

~~~typescript
function getName<T extends { name: string }>(
  value: T
): string {
  return value.name;
}
~~~

Objects without `name` fail at compile time (absent unsafe casts); external JSON still requires runtime decoding.

### Exercise 18 — Caller-supplied comparators

No single ordering fits arbitrary `T`. Accept a comparator explicitly:

~~~typescript
type Compare<T> = (left: T, right: T) => number;

function maximum<T>(
  left: T, right: T, compare: Compare<T>
): T {
  return compare(left, right) >= 0
    ? left
    : right;
}
~~~

Callers supply consistent ordering rules instead of assuming universal `>` semantics.

### Exercise 19 — `ReadonlyArray` and `Cell`

`ReadonlyArray<Dog>` acts safely as `ReadonlyArray<Animal>` because readers only inspect `Animal` fields and cannot append non-`Dog`s.

`Cell<T>` both **produces `T`** (`get`) and **consumes `T`** (`set`), making it **invariant** under strict function properties. Assigning `Cell<Dog>` to `Cell<Animal>` would let callers write non-`Dog` `Animal`s.

### Exercise 20 — Mutable array aliasing

Aliasing `Dog[]` as `Animal[]` permits pushing a plain `Animal` missing `breed`, causing runtime crashes when later treated as `Dog`. `ReadonlyArray` forbids `push` on that view, though separate mutable aliases and un-frozen inner elements still require discipline.

### Exercise 21 — `unknown` and decoders

`as Dog` creates no `breed` field and turns no number into a string. Minimal decoder:

~~~typescript
type Dog = Readonly<{ name: string; breed: string }>;

function decodeDog(raw: unknown): Dog {
  if (raw === null || typeof raw !== "object") {
    throw new Error("Not an object");
  }
  const item = raw as Record<string, unknown>;
  if (typeof item.name !== "string" ||
      item.name.trim() === "" ||
      typeof item.breed !== "string" ||
      item.breed.trim() === "") {
    throw new Error("Invalid Dog");
  }
  return { name: item.name, breed: item.breed };
}
~~~

Real systems also check allowed breeds, lengths, ownership, and versions. Compile-time `Dog` cannot validate HTTP payloads.

### Exercise 22 — Functions returning `never`

In TypeScript, `() => never` satisfies `() => Animal` structurally because `never` produces no mismatched return value. That **does not mean it returns an `Animal`**—it throws or loops forever. Return subtyping never proves termination.

### Exercise 23 — Java type erasure

Runtime instances erase generic element parameters, so `List<String>` and `List<Integer>` share `ArrayList.class`. `instanceof List<?>` checks only that it is a `List`; JSON decoding must validate each element or use structured type tokens.

### Exercise 24 — Function types and side effects

Both share `Order → Money`, so ordinary Java/TypeScript signatures cannot tell them apart. Separate cleanly:

~~~text
Application shell:
  rateSnapshot = exchangeRateGateway.load(...)
  policySnapshot = loadTrustedPolicy(...)
  order = validate(rawOrder)

Pure core:
  quote = calculateMoney(order, rateSnapshot, policySnapshot)

Shell:
  audit, persist, publish event per contract
~~~

Handle gateway timeouts and retries in the shell; keep the core operating purely on captured snapshots.

### Exercise 25 — Parameterless `create<T>()` lacks information

Without parameters, `create<T>(): T` knows no constructor, input data, or contract for `T`—and both Java erasure and TypeScript compilation strip `T` at runtime.

If you want to create `T` from a factory:

~~~typescript
function create<T>(factory: () => T): T {
  return factory();
}
~~~

If you want to decode JSON into `T`:

~~~typescript
function decode<T>(
  raw: unknown,
  decoder: (value: unknown) => T
): T {
  return decoder(raw);
}
~~~

**Factories** instantiate new objects; **decoders** validate existing raw data. Keep the two responsibilities distinct.

### Exercise 26 — Capstone API design

TypeScript solution:

~~~typescript
type Animal = Readonly<{ name: string }>;
type Dog = Readonly<{ name: string; breed: string }>;
type Predicate<T> = (value: T) => boolean;

function filterDogs(
  dogs: ReadonlyArray<Dog>,
  rule: Predicate<Dog>
): Dog[] {
  return dogs.filter(rule);
}

function labelDogs(
  dogs: ReadonlyArray<Dog>,
  label: (animal: Animal) => string
): string[] {
  return dogs.map(label);
}

const hasName: Predicate<Animal> =
  animal => animal.name.trim().length > 0;
const isShiba: Predicate<Dog> =
  dog => dog.breed === "Shiba";

const dogs: ReadonlyArray<Dog> = [
  { name: "Milo", breed: "Shiba" },
  { name: "Luna", breed: "Husky" }
];

const named = filterDogs(dogs, hasName);
const shibas = filterDogs(dogs, isShiba);
const labels = labelDogs(dogs, a => a.name);
~~~

`Predicate<Animal>` fits safely into `Predicate<Dog>` under strict TypeScript; `Animal`-accepting `label` maps `Dog`s cleanly; `ReadonlyArray` protects inputs statically while boundary **decoders** validate incoming JSON.

Java 8 signatures:

~~~java
static List<Dog> filterDogs(
    List<Dog> dogs,
    Predicate<? super Dog> rule
);

static List<String> labelDogs(
    List<Dog> dogs,
    Function<? super Dog, ? extends String> label
);
~~~

These are **design signatures** (not standalone compilable Java without bodies/imports). `Predicate<? super Dog>` accepts both `Animal` and `Dog` predicates; `Function<? super Dog, ? extends String>` accepts `Function<Animal,String>` (and since `String` is `final`, `Function<? super Dog,String>` works equally well when no subtype return flexibility is needed).

Minimum tests to include:

1. `Predicate<Animal>` filters `Dog`s by `Animal` fields.
2. `Predicate<Dog>` filters `Dog`s by `breed`.
3. An `Animal` mapper labels all `Dog`s.
4. Empty lists return empty lists cleanly.
5. JSON with numeric `breed` is rejected by the decoder.
6. JSON missing `name`/`breed` or having blank strings is rejected.
7. Source collections remain unmutated after filter/map.
8. Throwing callbacks propagate or convert per contract without fabricating dummy data.
9. Pure policies evaluated against a fixed request snapshot remain deterministic across repeated runs.
10. Intentionally ill-typed callback assignments fail compilation under strict TS / Java generics.

Key reminder: **variance widens valid callback reuse while preserving type safety; runtime validation and domain specs protect real data meaning**.

## 22. Summary: Just Enough Genericity, Safe Along Data Flow

### 22.1. Concept map

~~~mermaid
flowchart TD
    A["Function Type A → B"] --> B["Subtyping and Substitutability"]
    B --> C["Input: Contravariant"]
    B --> D["Output: Covariant"]
    C --> E["TypeScript strict function properties"]
    C --> F["Java ? super T"]
    D --> G["Factory / Supplier output"]
    D --> H["Java ? extends R"]
    E --> I["Generic HOF / map / filter"]
    F --> I
    G --> I
    H --> I
    I --> J["Parametricity + constraints"]
    J --> K["Runtime validation"]
    J --> L["Effects and domain invariants"]
    K --> M["Clear, testable APIs"]
    L --> M
~~~

### 22.2. TypeScript-to-Java quick reference

| Need | TypeScript strict | Java 8+ |
| --- | --- | --- |
| Handler taking `Dog` | `(dog: Dog) => void` | `Consumer<Dog>` |
| Pass `Animal` handler where `Dog` arrives | Assign `Handler<Animal>` to `Handler<Dog>` (function type) | `Consumer<? super Dog>` |
| Factory needing `Animal` given `Dog` | Assign `Factory<Dog>` to `Factory<Animal>` | `Supplier<? extends Animal>` |
| Mapper `Dog -> Animal` | `(Dog) => Animal`, accepts `(Animal) => Dog` | `Function<? super Dog, ? extends Animal>` |
| Read subtype sequence | `ReadonlyArray<Animal>` from `ReadonlyArray<Dog>` | `List<? extends Animal>` |
| Append `Dog` to collection | Appropriate `Writer`/`Sink<Dog>` | `List<? super Dog>` |
| Read-write container | `Cell<T>` invariant under function properties | `List<T>` invariant |
| Runtime type limits | TS types erased at JS runtime | Java generic type erasure |
| Side-effect safety | Not guaranteed by types alone | Not guaranteed by types alone |

These pairs compare **intent and substitutability**; watch language-specific exceptions such as **TypeScript method bivariance** and Java overload/inference rules by inspecting actual signatures rather than relying blindly on tables.

### 22.3. Pre-release checklist for generic HOFs

1. **Inputs:** Does the callback accept every value callers can pass?
2. **Outputs:** Do outputs satisfy at least what callers require?
3. **Variance:** Did strict TS avoid method bivariance traps, and did Java align `super`/`extends` properly?
4. **Constraints:** Do operations on `T` have explicit bounds or callbacks?
5. **Mutation:** Can collections be aliased across incompatible element views?
6. **Snapshots:** Could `Readonly`/covariant views share mutable underlying data?
7. **Null/`unknown`:** Are external inputs decoded before trusting types?
8. **Erasure:** Are type arguments mistakenly expected to validate or instantiate at runtime?
9. **Errors:** Are exceptions, `Result`, and `Promise` failures modeled cleanly?
10. **Effects:** Do callbacks touch clocks, networks, or shared state?
11. **Tests:** Are both compile-time rejections and runtime outcomes tested?
12. **Domain:** Are business policies verified beyond mere type compatibility?
13. **Clarity:** Does genericity genuinely pay off instead of burying simple intent?

### 22.4. Five condensed principles

**One:** **`A → B`** specifies accepted inputs and output shape, not purity, totality, speed, or error freedom.

**Two:** Safe callback substitution follows **accept wider, return narrower**—**contravariant inputs and covariant outputs**.

**Three:** **Java generic invariance** respects function variance by using **use-site bounded wildcards**—especially **`Function<? super T, ? extends R>`**—to widen compatibility safely.

**Four:** Genericity has boundaries. `T` grants no automatic fields, constructors, orderings, or decoders; supply them via **constraints, callbacks, factories, comparators, or runtime tokens**.

**Five:** Type systems are a **valuable guardrail**, never the sole defense. Runtime validation, ownership/immutability, isolated effects, and tests deliver real reliability.

### 22.5. Conclusion

**Function types and variance** give us principled rules for passing callbacks safely: **keep inputs broad enough and outputs specific enough**. Strict TypeScript checks this directly on function types; Java expresses it through **functional interfaces, generics, and `? super` / `? extends`** at use sites, enabling reusable HOFs and pipelines free of unsafe casts.

Yet **genericity is bounded**. Type parameter `T` ensures neither comparability nor constructibility nor domain invariants; well-typed callbacks can still perform side effects, throw, return bad data, or read stale snapshots. Aim to be **just generic enough at real variation points**, keep data immutable and typed for clear reasoning, and enforce the rest through **runtime validation, domain rules, and tests**.
