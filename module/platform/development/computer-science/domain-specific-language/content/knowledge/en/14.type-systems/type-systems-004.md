# Subtyping and Polymorphism in DSL Type Systems

A DSL often models domain concepts using data types. When a domain has multiple related kinds of objects, the type system needs to express relationships between them and allow an operation to work with multiple suitable kinds of values. Two important concepts are **subtyping** and **polymorphism**.

Subtyping specifies whether a value of a specific type can be used where a more general type is required. Polymorphism allows the same interface or piece of code to work with multiple forms of values. In a DSL, these two mechanisms allow a shipping rule to accept multiple vehicle types, a workflow to handle multiple event types, or an expression to work with different object types that share a common contract.

For example, a logistics domain has the type `Vehicle` and specialized types `Car`, `Truck`, and `Motorbike`. A fee-calculation function taking `Vehicle` can accept a `Car` if `Car` is a valid subtype of `Vehicle`.

## 1. What Is Subtyping?

**Subtyping** is a relationship between two types indicating whether a value of one type can be safely used at a position requiring the other type.

Notation:

```text
S <: T
```

read as "S is a subtype of T." If `S <: T`, a value of type S can be accepted where T is expected, according to the rules of the type system.

Examples:

```text
Car <: Vehicle
Truck <: Vehicle
Motorbike <: Vehicle
```

- **Supertype:** the general type used as a shared contract.
- **Subtype:** a specialized type that satisfies the supertype's contract and may add properties or behaviors.
- **Subtype relation:** the relationship determining which type can substitute for which.

Not every business relationship is a subtype relationship. `Engine` is a component of `Car`, but that does not make `Engine <: Car`. Composition (*has-a*) is different from subtyping (*is-a*).

### Common Properties

**Reflexivity:** every type is a subtype of itself.

```text
T <: T
```

**Transitivity:** if S is a subtype of T and T is a subtype of U, then S is also a subtype of U.

```text
S <: T
T <: U
---------
S <: U
```

For example, `ElectricCar <: Car` and `Car <: Vehicle` imply `ElectricCar <: Vehicle`.

In a normalized type system, if two types are subtypes of each other, they are usually considered equivalent with respect to the ordering relation. Type aliases and equivalent types can complicate type identity, yet the system must avoid relationship cycles that cause ambiguity.

## 2. How Does Subtyping Differ from Class Inheritance?

**Class inheritance** is a mechanism in which a subclass inherits fields or methods from a superclass. **Subtyping** is a type-system relationship: a subtype value can be used where a supertype is required.

The two concepts often appear together, but they are not identical:

- A subclass typically creates a subtype relationship with its superclass.
- Interfaces or protocols can establish subtype relationships without inheriting state or implementation code.
- Structural systems can determine subtyping from supported members without needing an inheritance declaration.
- Inheriting implementation code does not automatically guarantee the subtype's behavior satisfies the supertype's contract.

For example, `JsonRecord` and `DatabaseRow` can both provide `getField(name)`. A structural DSL can treat both as subtypes of `FieldReadable` even if they do not inherit from the same class.

## 3. Nominal and Structural Subtyping

### Nominal Subtyping – Subtyping by Declaration

In **nominal subtyping**, the subtype relationship is established by explicit declarations such as `extends` or `implements`.

```text
type Vehicle {
    field registrationNumber: String
    function move(): Unit
}

type Car extends Vehicle {
    field seatCount: Integer
}
```

`Car` is a subtype of `Vehicle` because the `extends Vehicle` declaration explicitly states that relationship.

The advantage is that type relationships are easy to look up and explain, and two types that coincidentally share fields are prevented from being treated as interchangeable. In return, types must declare compatibility; a type that happens to have all required members does not automatically become a subtype.

### Structural Subtyping – Subtyping by Structure

In **structural subtyping**, a type is a subtype if its structure satisfies the requirements of the general type.

```text
type Movable {
    function move(): Unit
}
```

A type with a `move(): Unit` method can satisfy `Movable` without needing an implements declaration.

This approach is convenient when integrating records, schemas, and data from multiple sources. However, relationships can arise unexpectedly when types happen to have the same structure; changing members can also alter subtype relationships.

| Criterion | Nominal | Structural |
|---|---|---|
| Basis | Names and relationship declarations | Members and their types |
| Explicitness | High | Can be implicit |
| Reusability | Requires declaring compatibility | Can use types unrelated by name |
| Risk | Declaring a relationship with incompatible behavior | Unexpected relationships arising |
| Suitability | Clear domain hierarchies | Records, schemas, protocols, and data integration |

A DSL can combine both: nominal subtyping for business entities, structural typing for records or object literals.

## 4. Substitutability and the Liskov Substitution Principle

An important goal of subtyping is **substitutability**: a subtype value can replace a supertype value without breaking correctness under the supertype's contract.

If `Car <: Vehicle`, a function taking `Vehicle` must be able to handle `Car` according to the guarantees published by Vehicle.

```text
function dispatch(vehicle: Vehicle): Route {
    return vehicle.planRoute()
}
```

The **Liskov Substitution Principle (LSP)** requires that objects of a subtype be able to replace objects of a supertype without breaking the correctness of the program.

Practical consequences:

- A subtype should not require stronger input conditions than the supertype's contract.
- A subtype should not weaken the supertype's output guarantees.
- A subtype must preserve invariants required by the supertype.
- A subtype should not throw exceptions or introduce behaviors contradicting the published contract.

Related concepts:

- **Precondition:** a condition the caller must satisfy before invoking an operation.
- **Postcondition:** what the operation guarantees after completion.
- **Invariant:** a condition that must always hold for valid states.

When overriding, a subtype should not tighten preconditions. It should accept at least every input the supertype accepts; postconditions should preserve or strengthen the supertype's guarantees.

For example, if `Vehicle.move()` is guaranteed to be callable on every vehicle, a subtype should not always throw an "unable to move" error. If an object has no movement behavior in the domain sense, model a different contract instead of forcing it into Vehicle.

## 5. Polymorphism

**Polymorphism** is the ability to use the same interface, expression, or piece of code with multiple forms of values. In **subtype polymorphism**, a variable or parameter with a general type can reference values belonging to multiple subtypes.

```text
function describe(vehicle: Vehicle): String {
    return vehicle.description()
}

describe(Car(...))
describe(Truck(...))
describe(Motorbike(...))
```

The describe function is declared once with type Vehicle and can accept multiple subtypes. Polymorphism enables logic reuse, extending the domain with new subtypes, and decoupling shared contracts from concrete implementations.

### Forms of Polymorphism

**Subtype polymorphism:** a subtype value is used where a supertype is expected; method calls can be dispatched based on the actual runtime type.

**Parametric polymorphism:** a function or type is parameterized over other types.

```text
type Box<T> {
    value: T
}

function identity<T>(value: T): T {
    return value
}
```

`Box<T>` can hold many kinds of values; identity works with T without knowing the concrete T. This mechanism is typically implemented using generics.

**Ad hoc polymorphism:** the same operation name has multiple implementations depending on argument types, typically via overloading or type classes.

```text
format(Integer) -> "42"
format(Date)    -> "2026-11-15"
format(Money)   -> "$42.00"
```

**Coercion:** the system automatically converts a value from one type to another according to rules. Coercion is not synonymous with subtyping: a value may be accepted via conversion without being a subtype of the target type.

| Form | Mechanism | Example |
|---|---|---|
| Subtype | Using a subtype value where a supertype is expected | Car passed to Vehicle |
| Parametric | Parameterized over types | Box<T> |
| Ad hoc | Selecting implementation by argument types | Overload format |
| Coercion | Value conversion | Integer to Decimal |

## 6. Static Type, Dynamic Type, and Dispatch

- **Static type:** the type determined from declarations and pre-execution analysis.
- **Dynamic type:** the concrete type of an object at runtime.

```text
let vehicle: Vehicle = Car(...)
```

In this example, the static type of vehicle is Vehicle; the dynamic type of the object is Car. The type checker only permits accessing members of Vehicle unless valid narrowing is applied.

**Dynamic dispatch** selects the implementation based on the object's actual runtime type. **Static dispatch** selects the implementation based on the static type and known signature.

**Method overriding** occurs when a subtype provides a replacement implementation for a supertype's method. **Overloading** occurs when multiple functions share the same name with different signatures and is usually resolved based on static types.

```text
type Vehicle {
    function fare(distance: Decimal): Money
}

type Car extends Vehicle {
    override function fare(distance: Decimal): Money {
        return distance * 2.5
    }
}

type Truck extends Vehicle {
    override function fare(distance: Decimal): Money {
        return distance * 5.0
    }
}

function calculate(vehicle: Vehicle, distance: Decimal): Money {
    return vehicle.fare(distance)
}
```

The call `vehicle.fare` can execute Car's or Truck's implementation depending on the dynamic type. Not every function requires dynamic dispatch; a DSL can use static dispatch for pure functions or overloads and dynamic dispatch for virtual/interface methods.

## 7. Interfaces, Abstract Types, and Protocols

A DSL can model shared contracts using interfaces, abstract types, or protocols.

```text
interface Payable {
    function amountDue(): Money
    function pay(method: PaymentMethod): Receipt
}
```

Types Invoice, Subscription, and Order can satisfy Payable if they provide the required operations.

- **Interface:** describes signatures or a set of behaviors that an implementing type must provide.
- **Abstract type/class:** a general type not necessarily instantiated directly; may provide partial implementation.
- **Protocol:** describes a set of behaviors a type must satisfy. Under structural typing, a type can satisfy a protocol without an explicit inheritance declaration.

Interfaces and protocols are useful when a type has multiple independent capabilities, such as Payable, Auditable, and Cancellable, rather than forcing every capability into a deep inheritance hierarchy.

## 8. Type Checking for Subtyping

The type checker determines whether a value can be used in a position expecting another type.

Basic assignment rule:

```text
Γ ⊢ value : S
S <: T
----------------
Γ ⊢ value : T
```

`Γ` is the typing environment; `Γ ⊢ value : S` means value has type S in that environment. If S is a subtype of T, value can be treated as T.

Example:

```text
let car: Car = Car(...)
let vehicle: Vehicle = car
```

The assignment is valid when `Car <: Vehicle`.

With a function:

```text
function dispatch(vehicle: Vehicle): Unit
```

the call `dispatch(Car(...))` is valid if Car is a subtype of Vehicle. If Engine is not a subtype, the type checker must reject it unless a conversion is defined.

A function declared to return Vehicle can return Car because the actual return type is a subtype of the declared type.

When checking overrides, the type checker must verify signatures, parameter counts, return types, whether the parent method can be overridden, visibility, and the language's variance rules. Type checking alone does not prove all business behaviors; LSP also requires contracts and behavioral tests.

## 9. Variance – Variability of Type Parameters

When a generic type contains a type parameter T, it must be determined whether subtype relationships propagate through parameterization. That is **variance**.

Suppose:

```text
Cat <: Animal
```

### Covariance

A generic type is covariant if the subtype direction is preserved:

```text
Cat <: Animal
Source<Cat> <: Source<Animal>
```

This suits structures that only provide T for reading. Kotlin uses `out`:

```kotlin
interface Source<out T> {
    fun get(): T
}
```

Source<Cat> can be used as Source<Animal> because it only returns T.

### Contravariance

A generic type is contravariant if the subtype direction is reversed:

```text
Cat <: Animal
Consumer<Animal> <: Consumer<Cat>
```

A consumer that accepts any Animal can accept a Cat. Kotlin uses `in`:

```kotlin
interface Consumer<in T> {
    fun accept(value: T)
}
```

### Invariance

A generic type is invariant if no subtype relationship is inferred between parameterized variants:

```text
Cat <: Animal
MutableBox<Cat> </: MutableBox<Animal>
MutableBox<Animal> </: MutableBox<Cat>
```

Containers that both read and write usually need invariance. If MutableBox<Cat> were used as MutableBox<Animal>, a caller could write a Dog into a container meant only for Cats.

Java generics are invariant by default. Wildcards support variance at use sites:

```java
void copy(
    List<? extends Number> source,
    List<? super Number> destination
) {
    for (Number value : source) {
        destination.add(value);
    }
}
```

The PECS principle: Producer Extends when reading values from a collection; Consumer Super when writing values into a collection. This is Java's use-site variance, differing from Kotlin's declaration-site variance `out` and `in`.

| Variance | Relationship | Use When |
|---|---|---|
| Covariant | Same direction | Producer only returns T |
| Contravariant | Reversed direction | Consumer only accepts T |
| Invariant | No relationship inferred | Container reads and writes T |

## 10. Variance of Function Types

A function type `(A) -> R` accepts A and returns R. Function parameters are typically contravariant, and return types are typically covariant:

```text
If A2 <: A1 and R1 <: R2
then (A1 -> R1) <: (A2 -> R2)
```

A function accepting A1 can accept A2 if A2 is a subtype of A1. A function returning R1 can be used where R2 is expected if R1 is a subtype of R2.

Example:

```text
(Animal -> Cat) <: (Cat -> Animal)
```

The left function can accept a Cat because Cat is an Animal, and returns a Cat, which is also an Animal. This rule is useful when a DSL supports callbacks, handlers, rule functions, or function values.

## 11. Multiple Inheritance and Interface Conflicts

A type can satisfy multiple contracts:

```text
type SmartDevice implements Connectable, Measurable, Auditable
```

This is flexible, but can create conflicts if multiple interfaces provide default methods with the same name. The DSL must specify:

- Whether multiple supertypes are allowed.
- If multiple supertypes declare the same method, which implementation is chosen.
- Whether the subtype must override to resolve the conflict.
- Whether there is a method resolution order.
- Whether a type can satisfy multiple structural protocols simultaneously.

The **diamond problem** arises when a type inherits along multiple paths leading to the same ancestor:

```text
        Entity
       /      \
   Auditable  Versioned
       \      /
     Document
```

If the branches provide different default implementations, Document can encounter a conflict. The language needs rules for selecting an implementation or requiring an explicit override.

## 12. Union Types, Intersection Types, and Type Narrowing

### Union Type

A union `A | B` represents a value belonging to A or B:

```text
type PaymentResult = Success | Declined | Pending
```

When handling it, the DSL can require pattern matching to distinguish cases.

### Intersection Type

An intersection `A & B` represents a value simultaneously satisfying both types:

```text
type ManagedResource = Resource & Auditable
```

A ManagedResource value must satisfy both the Resource and Auditable contracts.

### Top and Bottom Types

- **Top type:** the most general type; every value can be viewed as belonging to this type, such as Any or Object in some languages with their own semantics.
- **Bottom type:** a type with no normal values or a subtype of every other type, such as Nothing or Never.

Do not assume Any, Object, Null, and Never are synonymous across DSLs.

**Type narrowing** narrows the possible type based on a condition:

```text
function estimate(vehicle: Vehicle): Decimal {
    if vehicle is Truck {
        return vehicle.loadCapacity * 1.5
    }
    return vehicle.baseRate()
}
```

Inside the checked branch, the type checker can treat vehicle as Truck and allow accessing loadCapacity. With closed union types, pattern matching can be checked for exhaustiveness; if a new case is added without being handled, the compiler can warn.

## 13. Modeling Subtyping and Polymorphism in a DSL

A DSL can define types and contracts with its own syntax:

```text
interface DeliveryVehicle {
    function estimateHours(distance: Decimal): Decimal
}

type Bicycle implements DeliveryVehicle {
    override function estimateHours(distance: Decimal): Decimal {
        return distance / 15
    }
}

type Van implements DeliveryVehicle {
    override function estimateHours(distance: Decimal): Decimal {
        return distance / 40
    }
}

type Truck implements DeliveryVehicle {
    override function estimateHours(distance: Decimal): Decimal {
        return distance / 30
    }
}

function deliveryEstimate(
    vehicle: DeliveryVehicle,
    distance: Decimal
): Decimal {
    return vehicle.estimateHours(distance)
}
```

The deliveryEstimate function does not need to know whether the object is a Bicycle, Van, or Truck. It relies on the DeliveryVehicle contract and the runtime dispatches to the corresponding implementation.

When adding ElectricVan, it only needs to implement the contract if the semantics fit. The shared function continues working without adding type-checking branches for each type.

The DSL designer should clearly determine:

- Whether interfaces create abstract types or contracts.
- Whether implements establishes a nominal or structural relationship.
- Whether override is mandatory.
- How parameter and return types of overrides must be compatible.
- Whether method calls use static or dynamic dispatch.
- How instances are created and dynamic types are stored.
- How conflicts are resolved when there are multiple supertypes.

If the DSL lacks an object-oriented runtime, polymorphism can still be modeled using tagged unions, record variants, or dispatch tables. What matters is that the semantics of behavior selection are deterministic.

## 14. Common Design Mistakes

**Confusing inheritance with valid subtyping.** Code sharing does not automatically guarantee substitutability.

**Treating has-a as is-a.** Engine is a component of Car, not a subtype of Car because of that.

**Creating overly deep hierarchies.** Many inheritance layers make semantics and method resolution hard to understand; interfaces or composition may be more suitable.

**Violating LSP.** A subtype requires stronger inputs, weakens outputs, or throws errors contrary to the contract.

**Confusing overriding with overloading.** Overriding replaces implementation within a hierarchy; overloading selects a function by signature.

**Allowing covariance on mutable containers.** Wrong-typed values can be written into the structure; read/write containers are usually invariant.

**Not specifying dispatch.** The same expression can behave unpredictably if static vs. dynamic dispatch is unclear.

**Ignoring multi-interface conflicts.** Priority rules or mandatory overrides are needed.

**Using manual type checks everywhere.** Many checking branches may indicate an unmodeled shared contract. Pattern matching remains useful when handling closed sets of cases.

**Assuming coercion is subtyping.** Type conversion is a separate mechanism and should not be conflated with subtyping.

## 15. Design Principles for Subtyping in a DSL

- Identify shared contracts and behaviors before building hierarchies.
- Create supertypes when there is a genuinely shared contract, not just because types share a few fields.
- Keep subtypes substitutable for supertypes according to LSP.
- Use interfaces or protocols for independent capabilities.
- Choose nominal or structural subtyping deliberately.
- Publish variance rules; mutable containers usually need invariance.
- Specify dispatch, overload resolution, and multi-interface conflicts.
- Support diagnostics stating the expected type, received type, and missing subtype relationship.
- Consider sealed hierarchies or union types when the set of cases is closed; open hierarchies are better suited when plugins need extensibility.

## 16. Process for Analyzing Subtyping and Polymorphism

1. List domain types and shared behaviors.
2. Identify genuine is-a relationships between types.
3. Create supertypes or protocols for shared contracts.
4. Choose nominal or structural subtyping.
5. Verify substitutability under LSP.
6. Identify which operations require subtype polymorphism.
7. Specify static types, dynamic types, and dispatch.
8. Distinguish overriding, overloading, parametric polymorphism, and coercion.
9. Determine variance for generic types and function types.
10. Check safety of mutable collections and state.
11. Specify multiple inheritance, interface conflicts, and type narrowing.
12. Write valid examples, LSP-violation examples, and type-checking error examples.
13. Document type relationships and error messages.

## 17. Self-Check Questions

1. What is subtyping? What does the notation `S <: T` mean?
2. Distinguish supertype, subtype, and class inheritance.
3. How does nominal subtyping differ from structural subtyping?
4. What role do substitutability and the Liskov Substitution Principle play?
5. Why should a subtype not require a stronger precondition than its supertype?
6. How does subtype polymorphism differ from parametric polymorphism and ad hoc polymorphism?
7. How does a static type differ from a dynamic type?
8. How does dynamic dispatch differ from static dispatch and method overloading?
9. How do covariance, contravariance, and invariance differ?
10. Why are mutable collections usually invariant?
11. What variance do function types have in parameters and return types?
12. What sets of values do union types and intersection types represent?
13. How does type narrowing help when working with unions or supertypes?
14. What must a DSL specify when a type implements multiple interfaces?
15. Design a vehicle type hierarchy consisting of Vehicle, Car, and Truck, then write a function taking Vehicle and explain how dispatch works.

Once you understand subtyping and polymorphism, you can design type systems that express relationships between domain concepts, reuse logic through shared contracts, and control how specific types substitute for or extend general types in a DSL.
