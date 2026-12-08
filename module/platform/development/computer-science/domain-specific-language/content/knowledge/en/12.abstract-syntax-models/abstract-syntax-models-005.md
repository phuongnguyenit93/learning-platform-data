# Model Inheritance

In abstract model design, **model inheritance** is a way to build a new model based on an existing model. The new model receives the structures and rules defined in the parent model, and can then extend or specialize them to represent a more specific case.

Inheritance helps avoid duplicating common elements, expresses generalization–specialization relationships, and creates an extensible modeling system. In the context of a DSL (*Domain-Specific Language*), inheritance can appear in domain models, metamodels, data types, resource declarations, or constructs that the DSL allows users to extend.

For example, a `Vehicle` model can describe general vehicle traits such as identifier, brand, and manufacturing year. A `Car` model inherits from `Vehicle`, receiving those shared characteristics and adding door count and fuel type. An `ElectricCar` model can further specialize `Car` with battery capacity and driving range.

## 1. Parent Models and Child Models

In an inheritance relationship, the model providing the shared structure is called the **parent model** (*base* or *supermodel*). The model receiving that structure is called the **child model** (*derived* or *submodel*).

The relationship is usually expressed as "the child model is a kind of the parent model" (*is-a*). For example:

```text
Vehicle
   ├── Car
   │    └── ElectricCar
   └── Motorcycle
```

- `Vehicle` describes the concept of a vehicle in general.
- `Car` is a kind of `Vehicle`.
- `ElectricCar` is a kind of `Car`.
- `Motorcycle` is also a kind of `Vehicle`, but it is not a `Car`.

If `Vehicle` defines a `manufacturer` attribute, child models can use that attribute without redeclaring it. Each child model only adds its own specific characteristics.

### 1.1. Inheritance Is a Relationship Between Definitions

Inheritance is usually defined between types or model definitions; it does not mean a concrete object is copied into another object. An `ElectricCar` object can be treated as a `Car` or a `Vehicle` according to type relationships while remaining the exact same object.

Example:

```text
vehicle = ElectricCar(
    manufacturer = "Example Motors",
    model = "E1",
    batteryCapacity = 75
)
```

The object above has characteristics declared in `Vehicle`, `Car`, and `ElectricCar`. It is not three separate objects simply because the model has three inheritance levels.

### 1.2. Inheritance and Specialization

A child model typically specializes a parent model in one or more ways:

- Adding new attributes or relationships.
- Adding stricter constraints tailored to the specific case.
- Providing a concrete implementation or behavior for an operation declared in the parent model.
- Narrowing the set of valid values if doing so preserves substitutability under the parent model's contract.

The goal is to express what differs without repeating the entire shared structure.

## 2. What Can Be Inherited?

Inheritance is not limited to attributes. A modeling system may specify multiple kinds of elements passed from a parent model to a child model.

### 2.1. Attributes

A child model receives attributes declared in the parent model, along with their data types and associated metadata.

Example:

```text
abstract model Person {
    id: Identifier
    fullName: String
    birthDate: Date
}

model Employee extends Person {
    employeeCode: String
    startDate: Date
}
```

`Employee` has `id`, `fullName`, and `birthDate` in addition to its own two attributes `employeeCode` and `startDate`.

### 2.2. Relationships and Associations

A parent model can declare relationships with other models. If DSL rules permit, the child model inherits those relationships.

Example:

```text
model Person {
    address: Address
}

model Employee extends Person {
    department: Department
}
```

`Employee` has the `address` relationship inherited from `Person`, while also having its own relationship with `Department`.

When inheriting relationships, clarify multiplicity, navigability, ownership, lifecycle, and related constraints. Do not merely copy attribute names while ignoring link semantics.

### 2.3. Constraints and Invariants

A parent model can specify conditions that all child models must obey. For example, a `Person` always needs a valid identifier and name. The `Employee` model must preserve those conditions, in addition to its own rules such as employment start date not preceding birth date.

```text
abstract model Person {
    id: Identifier required
    fullName: String required

    invariant validName:
        length(fullName) > 0
}

model Employee extends Person {
    startDate: Date required

    invariant adultAtEmployment:
        yearsBetween(birthDate, startDate) >= 18
}
```

The syntax above is illustrative. A specific DSL may use annotations, constraint expressions, a rule language, or a custom validator.

Typically, mandatory constraints of the parent model continue to apply to child models. If a child model could arbitrarily disable an important invariant of the parent model, the meaning of the inheritance relationship would become unreliable.

### 2.4. Behavior and Operations

If a model declares behaviors or operations, a child model can inherit those operations. It can use the inherited implementation or provide a specialized implementation if the DSL supports overriding.

Object-oriented style example:

```java
abstract class Vehicle {
    abstract int rangeInKm();
}

class ElectricCar extends Vehicle {
    private final int batteryKwh;
    private final int kmPerKwh;

    ElectricCar(int batteryKwh, int kmPerKwh) {
        this.batteryKwh = batteryKwh;
        this.kmPerKwh = kmPerKwh;
    }

    @Override
    int rangeInKm() {
        return batteryKwh * kmPerKwh;
    }
}
```

`Vehicle` defines a contract that a vehicle can provide its driving range. `ElectricCar` implements that operation based on battery capacity and efficiency. This is a Java example to illustrate the concept; a modeling DSL may express operations declaratively in another way.

### 2.5. Metadata and Configuration

A parent model can provide labels, descriptions, access permissions, persistence rules, or metadata for code generators. It is necessary to specify clearly which metadata is inherited, which is replaced, and which is merged.

For example, a base model might declare `auditable = true`. A child model can inherit that setting, though it should not automatically disable it if the system requires all domain objects to have audit logs.

## 3. Abstract Models and Concrete Models

A parent model often represents a general concept. It may lack sufficient detail to construct a complete object and serve solely as a foundation for child models.

An **abstract model** cannot be instantiated directly if the DSL so specifies. It defines shared attributes, relationships, constraints, or behaviors.

A **concrete model** can be used to create objects or generate executable configurations.

Example:

```text
abstract model PaymentMethod {
    id: Identifier
    owner: Customer
    amount: Money
}

model BankTransfer extends PaymentMethod {
    bankAccount: BankAccount
    bankCode: String
}

model CardPayment extends PaymentMethod {
    cardToken: Secret
    lastFourDigits: String
}
```

`PaymentMethod` defines the shared parts of a payment method. `BankTransfer` and `CardPayment` describe concrete cases with their own data.

### 3.1. Why Use Abstract Models?

- Avoid creating objects at an overly general level that lack required data or behavior.
- Gather shared attributes and constraints in one place.
- Allow child models to be processed through a common type.
- Make clear which parts belong to the shared contract and which must be supplied by child models.

### 3.2. Abstract Methods or Attributes

An abstract model can declare members that do not yet have values or complete implementations. The child model must supply the missing parts before becoming a concrete model.

Example:

```text
abstract model Document {
    title: String
    abstract operation render(): Output
}

model PdfDocument extends Document {
    operation render(): Output = renderPdf()
}
```

If `PdfDocument` does not implement `render`, it can only remain an abstract model if the DSL allows it. If it is declared concrete, the validator must report an error for the missing required member.

## 4. Single Inheritance and Multiple Inheritance

### 4.1. Single Inheritance

Single inheritance allows each model to have at most one direct parent model.

```text
Vehicle
   └── Car
        └── ElectricCar
```

Advantages:

- Simple relationship structure.
- Easy-to-determine lookup order for attributes and behaviors.
- Fewer conflicts between parent models.
- Checking tools and model hierarchy views are easier to implement.

A limitation is that a model may need to reuse traits from multiple independent concepts. For example, `AmphibiousVehicle` has characteristics of both land vehicles and water vehicles. Single inheritance may force designers to introduce intermediate classes or shift some relationships to composition.

### 4.2. Multiple Inheritance

Multiple inheritance allows a model to have multiple direct parent models.

```text
LandVehicle      WaterVehicle
       \          /
        AmphibiousVehicle
```

`AmphibiousVehicle` can receive shared characteristics from both `LandVehicle` and `WaterVehicle`.

Hypothetical DSL example:

```text
model AmphibiousVehicle
    extends LandVehicle, WaterVehicle {
    waterDepthLimit: Meter
}
```

Multiple inheritance can increase reuse, but raises questions that must be resolved:

- Do two parent models have attributes or operations with the same name?
- If they have the same name but different types, what should the child model do?
- If both parent models define a behavior, which implementation is chosen?
- Can a shared ancestor model be inherited along multiple branches?
- How are lookup order and overriding rules determined?

If a DSL supports multiple inheritance, these rules must be explicitly specified. Without a practical need, single inheritance is usually easier to understand and maintain.

## 5. Inheritance Graphs and Processing Order

Inheritance relationships form a directed graph. An edge `A -> B` can be interpreted as `B` inheriting from `A`.

Example:

```text
           Entity
          /      \
      Person     Organization
          \      /
         Customer
```

If `Customer` inherits from both `Person` and `Organization`, the model may encounter conflicts if both branches define the same member. The graph must also be checked to avoid cycles.

### 5.1. Disallowing Inheritance Cycles

A model cannot inherit from itself, directly or indirectly.

Invalid example:

```text
ModelA extends ModelB
ModelB extends ModelC
ModelC extends ModelA
```

This relationship creates a cycle, making it infinite or undefined to determine the parent model, inherited members, and resolution order.

When loading models, tools should detect cycles using graph traversal or topological sorting. If detected, diagnostics should identify the chain of models involved in the cycle.

### 5.2. Processing Parent Models Before Child Models

To construct a child model, tools usually need to process parent models first. A topological order ensures that every parent model has been analyzed and validated before merging inherited members into the child model.

Example:

```text
BaseModel -> SharedModel -> ConcreteModel
```

Tools can:

1. Analyze `BaseModel`.
2. Validate and complete `SharedModel` based on `BaseModel`.
3. Complete `ConcreteModel` based on `SharedModel`.

With multiple inheritance, topological order must ensure all direct and indirect parents are processed before the child model.

## 6. Overriding Rules

A child model sometimes needs to provide a specialized version of an inherited member. Replacing a definition from a parent model is called **overriding**.

Example:

```text
abstract model Report {
    operation format(): String
}

model CsvReport extends Report {
    override operation format(): String = "CSV"
}

model JsonReport extends Report {
    override operation format(): String = "JSON"
}
```

Each child model provides its own formatting while conforming to the `format()` contract of `Report`.

### 6.1. Overriding Operations

If a parent model declares an overridable operation, the child model must preserve the signature and contract according to DSL rules. Some systems require an identical return type; some allow a more specialized return type (*covariant return type*).

Child models should not be allowed to arbitrarily change parameter counts, parameter types, or operation meaning if doing so breaks callers using the parent type.

### 6.2. Overriding Attributes

Overriding attributes is more complex than overriding behavior because attributes can affect storage, data types, schemas, constraints, and code generators.

For example, the parent model declares:

```text
abstract model Account {
    balance: Money
}
```

A child model should not arbitrarily change `balance` to `String` or change its meaning from current balance to credit limit. If specialization is needed, the DSL must clearly define compatible types and how constraints combine.

Many DSLs choose not to allow overriding already declared attributes; child models may only add new attributes. This is a simple way to avoid unpredictable schema changes.

### 6.3. Distinguishing Overriding and Shadowing

**Overriding** usually replaces inherited behavior under a defined contract. **Shadowing** occurs when a new declaration with the same name makes the old declaration unreachable in a scope.

The two concepts may look alike, yet their meanings differ. A DSL should clearly specify whether a same-named declaration in a child model is a valid override, shadowing, or a duplicate-definition error.

## 7. Conflicts in Multiple Inheritance

When multiple parent models supply the same member name, the child model may encounter a conflict.

Example:

```text
model Camera {
    resolution: Integer
}

model Display {
    resolution: String
}

model SmartDevice extends Camera, Display {
}
```

`SmartDevice` receives two `resolution` definitions with different types. Tools should not silently pick one type without explicit rules.

Possible strategies:

- **Reject conflicts:** report an error and require the child model to resolve it.
- **Require redeclaration:** the child model provides a unified definition if the DSL allows it.
- **Parent priority rule:** select the definition based on the order in which parents are declared. This easily surprises users if not clearly documented.
- **Namespacing:** keep members in separate scopes and require qualified references.
- **Conditional merging:** merge only when types and contracts are compatible under defined rules.

For DSLs aiming for predictability, rejecting ambiguous conflicts is usually the safest choice.

### 7.1. The Diamond Problem

The diamond problem occurs when two parent models inherit from the same root model, and a child model then inherits from both branches.

```text
          Base
         /    \
      Left    Right
         \    /
         Child
```

If `Base` defines an attribute or behavior `id`, does `Child` receive `id` once or twice? If `Left` and `Right` override it differently, which version takes effect?

Languages and modeling systems solve this in different ways: merging the root model, linearizing lookup order, requiring explicit overrides, or rejecting conflicting structures. Do not assume every system uses the same strategy.

### 7.2. Linearizing Lookup Order

Some systems construct a linear order from the inheritance graph to determine where attributes and behaviors are looked up. This order must remain consistent with parent–child relationships and language rules.

If a DSL uses parent declaration order to resolve conflicts, changing `extends A, B` to `extends B, A` can alter behavior. This is a risk that must be clearly stated in specifications and tested.

## 8. Inheriting Constraints and Invariants

Constraints are an important part of an abstract model. If a parent model specifies a condition that every object of that type must satisfy, child models must normally continue to guarantee that condition.

Example:

```text
abstract model Vehicle {
    weight: Kilogram required

    invariant positiveWeight:
        weight > 0
}

model ElectricVehicle extends Vehicle {
    batteryCapacity: KilowattHour required

    invariant positiveBattery:
        batteryCapacity > 0
}
```

An `ElectricVehicle` must satisfy both `positiveWeight` and `positiveBattery`.

### 8.1. Combining Constraints

A common rule is that invariants of both parent and child models apply together. If the parent has condition `P` and the child adds condition `Q`, a child object must satisfy:

\[
P \land Q
\]

This makes the valid domain of the child model narrower than or equal to that of the parent model.

### 8.2. Preconditions and Postconditions

For overridable operations, the contract must be examined:

- **Precondition:** condition that must hold before calling.
- **Postcondition:** condition guaranteed after the call succeeds.

By type substitutability principles, a child model should not require a stronger precondition that causes a call valid on the parent type to fail on the child type. Nor should a child model weaken a postcondition promised by the parent type.

For example, if `PaymentMethod.pay(amount)` allows any non-negative amount, `CardPayment` should not unexpectedly require the amount to be over 1,000,000 when the caller only knows it as `PaymentMethod`, unless the shared contract already specified that bound.

### 8.3. Type and Value-Domain Constraints

When a child model specializes an attribute's type, determine whether narrowing the value domain violates substitutability. For example, if the parent type allows all positive integers, a child type allowing only integers from 1 to 10 may cause operations valid on the parent type to become invalid on the child.

In data modeling, narrowing constraints is sometimes intentional for business reasons. However, if a child model is used where a parent model is expected, the system must ensure the contract still holds.

## 9. Model Inheritance and Substitutability

The Liskov Substitution Principle (LSP) states that an object of a subtype should be usable wherever a parent type is expected without breaking correctness under the parent type's contract.

For example, if a function accepts `Vehicle`, it should work with `Car` or `Motorcycle` without assuming every vehicle has a door count or a battery.

```java
void inspect(Vehicle vehicle) {
    System.out.println(vehicle.manufacturer());
}
```

The `inspect` function uses only features guaranteed by the `Vehicle` contract. If the function casts to `ElectricCar` to access `batteryCapacity`, it now depends on a concrete subtype rather than the parent model.

In model-based DSLs, LSP carries the same meaning: every child model should satisfy the shared contract advertised by the parent model. Otherwise, the inheritance relation may merely be syntactic reuse rather than a true type relationship.

## 10. Inheritance and Composition

Not every reuse relationship should be modeled with inheritance. Another option is **composition**, where one model contains or references another model as part of its structure.

Inheritance represents an "is-a" relationship. Composition usually represents a "has-a" or "part-of" relationship.

Example:

```text
Car extends Vehicle
```

A `Car` is a kind of `Vehicle`.

```text
Car contains Engine
```

A `Car` has an `Engine`; an engine is not a kind of vehicle.

### 10.1. Comparison

| Criterion | Inheritance | Composition |
|---|---|---|
| Relationship | Is-a | Has-a / part-of |
| Reuse | Receives structure and contract from parent model | Combines independent components |
| Coupling | Child model depends on parent's contract | Components can be swapped via interfaces |
| Extension | Add levels or branches in the hierarchy | Add, swap, or combine components |
| Risks | Deep hierarchies, conflicts, and cascading changes | Managing links and component lifecycles |

### 10.2. When Should Composition Be Used?

Composition is usually appropriate when:

- A model uses capabilities of another model without being a kind of it.
- Components can vary or be reused independently.
- You want to avoid deep inheritance trees.
- Behavior needs to be assembled flexibly by configuration.

For example, instead of creating `CarWithDieselEngine`, `CarWithElectricEngine`, `TruckWithDieselEngine`, and many more subclasses, you can model `Vehicle` containing an `Engine` component. The engine kind can be selected or swapped by configuration.

## 11. Inheritance in a DSL Metamodel

In DSL engineering, distinguish the **domain model** from the **metamodel**. The domain model describes concepts of an application or field. The metamodel defines the element types, attributes, relationships, and rules that valid models can use.

Inheritance can be used at both levels:

- In the domain model, `ElectricCar` inherits from `Vehicle`.
- In the metamodel, element type `ElectricCar` inherits from type `Vehicle`, thereby receiving attributes and relationships defined in the metamodel.

Metamodel-style example:

```text
abstract meta-class NamedElement {
    name: String
}

meta-class Service extends NamedElement {
    replicas: Integer
}

meta-class Database extends NamedElement {
    engine: DatabaseEngine
}
```

`Service` and `Database` both inherit the `name` attribute from `NamedElement`. Created DSL models can then use those element types.

### 11.1. Metaclass Inheritance vs. Model-Object Inheritance

Metaclass inheritance changes the set of element types the DSL understands. Model-object inheritance is a relationship between concrete definitions or elements inside a model.

These two levels can coexist, but they should not be confused. Changing the metamodel can affect parsers, validators, editors, and code generators; changing a domain model may affect only a single project or configuration set.

### 11.2. Example from Modeling Ecosystems

In metamodeling frameworks such as EMF/Ecore, an `EClass` can declare `ESuperTypes` to inherit structure from other classes. Inherited attributes and references are brought into the type model according to framework rules.

Conceptual example:

```text
EClass NamedElement
    EAttribute name : EString

EClass Service
    ESuperType NamedElement
    EAttribute replicas : EInt
```

This is a high-level description, not complete Ecore syntax. In an actual project, code generators and validators rely on the metamodel to instantiate or check model objects.

## 12. Process for Building an Inheritance Model

When designing a modeling system, you can follow these steps:

1. **Identify general concepts:** find attributes, relationships, rules, and behaviors genuinely shared across multiple types.
2. **Verify the is-a relationship:** use inheritance only if the child model is truly a valid kind of the parent model.
3. **Create the parent model:** gather shared parts into the base model; mark it abstract if it should not be instantiated directly.
4. **Create child models:** declare the parent model and add specialized parts.
5. **Define override rules:** specify which members may be overridden, which types are compatible, and how name collisions are resolved.
6. **Combine constraints:** ensure child models continue to satisfy parent invariants.
7. **Validate the graph:** detect cycles, missing parent models, and inheritance conflicts.
8. **Test substitutability:** use child models where parent models are expected to verify the contract.
9. **Document:** describe inherited members, override permissions, and versioning behavior.

## 13. Comprehensive Example: Order Model

Suppose an e-commerce system has several order types. All orders have an ID, creation date, customer, and status. Some types have extra specific data.

```text
abstract model Order {
    id: OrderId required
    createdAt: DateTime required
    customer: Customer required
    status: OrderStatus required

    invariant hasIdentity:
        id != null
}

model OnlineOrder extends Order {
    shippingAddress: Address required
    deliveryMethod: DeliveryMethod
}

model StorePickupOrder extends Order {
    pickupStore: Store required
    pickupCode: String required
}
```

`Order` holds shared components. `OnlineOrder` adds shipping address and delivery method. `StorePickupOrder` adds pickup store and pickup code.

A service can accept type `Order` to perform common operations:

```java
void recordCreation(Order order) {
    audit(order.id(), order.createdAt(), order.customer());
}
```

The service does not need to know whether the order is home-delivered or picked up in store. When specific handling is required, the system can use polymorphic operations, pattern matching, or a classification mechanism supported by the DSL.

If every order always required a shipping address, placing that attribute on `Order` would be wrong for `StorePickupOrder`. Inheritance allows putting common parts in the parent and specific parts in each child without forcing every order type to carry inappropriate data.

## 14. Parent Model Changes and Cascading Impact

A change in a parent model can affect all direct and indirect child models. Consequently, a parent model often becomes a broad-impact contract.

For example, adding a required `tenantId` attribute to `Entity` may force every child model to supply a value. Changing the type of a shared attribute can affect schemas, validators, generated code, and saved data.

When changing a parent model, consider:

- Which child models are affected.
- Whether new attributes are required or have default values.
- Whether new constraints invalidate previously valid data.
- Whether existing overrides remain compatible.
- Whether code generators and generated APIs change.
- Whether saved data requires migration.

A system can use versioning for metamodels or base models to manage breaking changes. Migration tools can help convert old models to the new structure.

## 15. Common Mistakes

**Using inheritance just to avoid a few duplicate lines.** If the is-a relationship does not hold, composition or a shared component may be more appropriate.

**Making the parent model overly general.** A base model containing many attributes irrelevant to all child models produces an unclear contract and redundant data.

**Overly deep inheritance trees.** Many intermediate layers make it hard for readers to tell where attributes or behaviors come from, while magnifying cascading impact when editing a parent model.

**Overriding without a contract.** If a child model arbitrarily alters the type or meaning of an operation, code using the parent type can malfunction.

**Failing to handle multiple-inheritance conflicts.** Two parent models can declare the same name with different types or meanings. Tools must detect this and enforce clear rules.

**Ignoring inheritance cycles.** Cycles prevent parent–child relationships from resolving finitely and must be detected when loading models.

**Confusing metamodel inheritance with domain-model inheritance.** The two levels have different scopes of impact and different tooling.

**Failing to test substitutability.** A child model must satisfy the contract published by the parent model if it is used in place of the parent type.

## 16. Key Takeaways

- Model inheritance allows a child model to receive structure and rules from a parent model and then specialize them.
- A parent model usually holds shared attributes, relationships, invariants, or behaviors; a child model adds specialized parts.
- An abstract model defines a shared contract without necessarily being directly instantiable.
- Single inheritance is easier to resolve; multiple inheritance requires clear rules for conflicts and the diamond problem.
- Overriding must preserve the parent model's contract; do not confuse overriding with shadowing.
- Inheritance cycles must be rejected or handled by a clear rule; the common approach is to forbid cycles.
- Inheritance expresses an is-a relationship; composition is more suitable for has-a or part-of relationships.
- In DSLs, inheritance can appear in both domain models and metamodels; the two levels should not be confused.
- Changes to a parent model can impact all child models, validators, code generators, and data.

## 17. Self-Check Questions

1. What is model inheritance, and how does a parent model differ from a child model?
2. Why is an inheritance relationship typically described as an is-a relationship?
3. Which components of a parent model can be inherited?
4. How does an abstract model differ from a concrete model?
5. State one advantage and one limitation of multiple inheritance.
6. In what structure does the diamond problem appear? Why are resolution rules needed?
7. Distinguish overriding from shadowing.
8. Why should a child model preserve the invariants of its parent model?
9. Distinguish inheritance from composition using the example of `Car`, `Vehicle`, and `Engine`.
10. How does inheritance in a metamodel differ from inheritance between domain models?
11. Why do DSL tools need to detect cycles in the inheritance graph?
12. When adding a required attribute to a parent model, which parts of the system may need to be updated?
