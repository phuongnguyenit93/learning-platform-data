# Two Phases: Object Instantiation and Property Population from Data

## 1. The Problem: From Stored Data to a Java Object

When calling a repository to read data, the application typically receives a domain object directly:

```java
Optional<Product> result = productRepository.findById(101L);
```

In modules that use Spring Data's object mapping infrastructure, behind that result is a process that converts data into an object. The infrastructure must answer two distinct questions:

1. **How is the initial instance created?**
2. **After the instance exists, which persistent properties still need to receive values?**

These are the two phases of **object instantiation** and **property population**. The first phase uses an appropriate constructor or factory method. The second phase supplies the remaining values to the object through an update mechanism supported by the mapping.

In **SPRING_DATA_COMMONS**, this is the foundation for understanding domain metadata, mutable/immutable models, and how store modules reconstruct data. It also helps distinguish what is common across Spring Data from behavior specific to a datastore.

Important scope note: not every Spring Data repository directly uses the same object converter. For example, with Spring Data JPA, the persistence provider is primarily responsible for entity materialization according to JPA rules. Do not use the Commons mapping constructor examples below to conclude that a JPA entity can omit all JPA requirements.

## 2. The Two-Phase Model

### 2.1. Phase One: Creating the Initial Instance

The mapping infrastructure uses the domain type's metadata to determine an appropriate creator. A creator can be a constructor or a factory method recognized by the mapping mechanism.

Creator arguments are retrieved from the source data according to metadata and converted to the target type when needed. The creator receives those values and creates the initial instance.

For example, with the constructor:

```java
Product(String name)
```

the infrastructure needs to resolve the value of the `name` property and invoke the corresponding constructor. At this point a `Product` exists, yet you cannot conclude that all of its persistent properties already hold values from the data source.

### 2.2. Phase Two: Populating the Remaining Properties

After creating the instance, the infrastructure examines the persistent properties not supplied through the creator. Depending on metadata and mutability capabilities, it may:

- Assign directly to the field.
- Invoke a setter when property access configuration requires it.
- Invoke a `with...` method to obtain a new copy of an immutable object.
- Use a copy creation mechanism via the persistence constructor if the model structure and mapping support it.

Properties already passed into the creator do not need to be reassigned during normal population. If the creator already received all properties that need to be materialized, the population phase may have no work left to do.

```mermaid
flowchart TD
    A[Data from datastore] --> B[Read domain type metadata]
    B --> C[Resolve arguments for creator]
    C --> D[Invoke constructor or factory]
    D --> E[Initial instance]
    E --> F{Any properties remaining for population?}
    F -->|No| I[Return resulting object]
    F -->|Yes| G[Handle identifier if not via creator]
    G --> H[Populate remaining properties]
    H --> I
```

The diagram illustrates logical responsibilities. A converter can read and convert each value right when needed; it is not required to transform all data into an intermediate map before invoking the constructor.

### 2.3. Two Phases Do Not Mean Two Instances

With a mutable object, the two phases typically update the same instance. With an immutable object, population may create copies, making the final instance different from the initial instance.

Therefore, it is important to distinguish:

- **Initial instance:** the direct result of the creator.
- **Current instance:** the latest object after each update step.
- **Resulting instance:** the final object returned by the converter to the caller.

This distinction is especially important when reading mapping code or writing a custom converter.

## 3. Metadata Connects Source Data to Domain Properties

### 3.1. More Than Just Looking at Field Names in Data

The infrastructure needs to know more than the list of fields in a Java class:

| Metadata information | Role during object construction |
|---|---|
| Domain type | Determines the kind of object to create |
| Selected creator | Determines the constructor/factory and parameter list |
| Persistent properties | Determines the state belonging to the storage model |
| Identifier | Identifies the object; may need early population |
| Property type | Supports converting data to Java types |
| Storage name and property name | Connects the source schema to the domain |
| Access strategy | Determines whether to use field, setter, or another update path |
| Transient properties | Excluded from normal persistent population |

In the Commons infrastructure, abstractions such as `PersistentEntity` and `PersistentProperty` represent metadata at the type and property levels respectively. Store modules add specific interpretations for their own data sources.

If the datastore uses the name `product_name` while the domain uses `name`, the module's naming rules must connect the two names. There is no universal rule that constructor parameters must always carry the exact column or field name from the datastore.

### 3.2. Constructors Receive Data Values, Not Automatically Spring Beans

A domain constructor is not the constructor of a service autowired in the usual way.

```java
Product(String name)
```

In a materialization context, `name` is a value to be resolved from data and metadata. The infrastructure does not look for a Spring bean of type `String` to inject into that parameter.

Similarly, adding a `PricingService` parameter to a persistence constructor does not automatically inject that service. If the parameter has no resolution path compatible with the active mapping, reading may fail.

Domain objects created by a mapper also do not automatically become Spring beans. This differs from an entity managed inside a JPA persistence context; the two management concepts have different purposes and lifecycles.

### 3.3. Parameter Name Information Is Required

To match constructor parameters to properties, mapping needs appropriate name information. For regular Java classes, a common approach is compiling with parameter name metadata using the `-parameters` option. Records provide this information through record components and the canonical constructor.

If required metadata is missing, the framework may fail to resolve parameters even if the constructor appears to have the right data types. You should not rely on the assumption that mapping matches parameters by the declaration order of fields in source code.

The creator-selection annotation and parameter name metadata solve two different problems: selecting the right constructor does not guarantee that every parameter of that constructor can be resolved.

## 4. Complete Example with a Partially Mutable Object

### 4.1. The `Product` Model

The example below is for a module that supports the corresponding Spring Data annotations and object mapping. It illustrates how an object is constructed; repository, converter, and datastore connection configuration are provided by the specific module.

```java
package com.example.catalog;

import org.springframework.data.annotation.AccessType;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public class Product {

    @Id
    private Long id;

    private final String name;

    @AccessType(AccessType.Type.PROPERTY)
    private int quantity;

    @PersistenceCreator
    public Product(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
        this.quantity = quantity;
    }
}
```

Here:

- `@PersistenceCreator` explicitly specifies the constructor used to construct the object from data.
- `name` is immutable state supplied directly via the constructor.
- `id` is a mutable property, not in the creator parameter list.
- `quantity` is also not in the creator, but is configured with property access to use the getter/setter.

The annotations are imported from Spring Data. Do not replace them with identically named annotations from another framework and expect every module to handle them the same way.

### 4.2. Source Data for a Single Read

Suppose after applying naming rules and necessary conversions, the data source provides the corresponding values:

```text
id       = 101L
name     = "Ballpoint pen"
quantity = 12
```

This is a representation of values for analysis, not a required query syntax or schema of a particular datastore.

### 4.3. Tracing State Step by Step

| Stage | Action | `id` | `name` | `quantity` |
|---|---|---:|---|---:|
| Before instantiation | Resolve `name` argument | No object yet | No object yet | No object yet |
| After creator | Invoke `new Product("Ballpoint pen")` | `null` | `Ballpoint pen` | `0` |
| Identifier population | Assign `id` from data | `101L` | `Ballpoint pen` | `0` |
| Remaining population | Invoke `setQuantity(12)` | `101L` | `Ballpoint pen` | `12` |
| Complete | Return resulting instance | `101L` | `Ballpoint pen` | `12` |

The `null` and `0` values immediately after the constructor in the example come from Java field initialization rules and the constructor as written. They are not proof that missing datastore values are always mapped to those values.

`name` is not assigned a second time during normal population because it is already a creator parameter. `id` is handled in the population phase because the constructor did not receive the identifier. `quantity` goes through the setter because the example specified property access.

### 4.4. Why Having a Setter Does Not Guarantee It Will Run

If property access configuration is removed, a mapper using field access may assign directly to the `quantity` field. In that case, validation logic inside the setter does not run by default.

Therefore, the statement "all data read from a repository goes through setters" is false. To rely on a setter to enforce constraints, you must ensure the module's access metadata actually selects that path.

Nor should you generalize that every mapper or JPA provider interprets Commons access annotations the same way. Identify which infrastructure is responsible for constructing the specific domain type.

## 5. Why Does the Identifier Receive Early Attention?

In the population process of the shared mapping infrastructure, the identifier is processed before the remaining properties when it was not supplied through the creator and needs to be assigned from data.

One reason is to support object identification when building graphs with cyclic references. Once an object with an identifier exists, the converter has a basis to associate references being materialized with an object already present in its reading context.

Conceptual example:

```text
Department(id = D1) -> manager -> Employee(id = E1)
Employee(id = E1)   -> department -> Department(id = D1)
```

Knowing the department's identity early is useful when resolving the back-reference to the department. However, keep three limitations in mind:

1. If the identifier already passed through the creator, there is no requirement to reassign it just to repeat this order.
2. There is no guarantee that all remaining properties are assigned in the order fields appear in the Java file.
3. Identifier-first does not automatically solve every constructor cycle or every kind of reference across all datastores.

For instance, if `Department`'s constructor requires a complete `Employee`, and `Employee`'s constructor requires a complete `Department`, it may not be possible to create the first instance. You must design references or materialization in a way suited to the module rather than relying solely on identifier assignment order.

How references are stored, lazy/eager loading, tracking already-read objects, and the number of queries involved all depend on the store module. These are not universal guarantees of `Repository` or `CrudRepository`.

## 6. Population Paths and Consequences

### 6.1. Direct Field Assignment

For mutable properties with field access, the mapper can assign directly to the field, even when the domain API provides no public setter, provided the runtime and mapping access mechanisms allow it.

```java
private Long id;
```

There is no `setId` in the `Product` example, but that does not mean the `id` field cannot be mapped. Conversely, having a setter on a field does not automatically force the mapper to use the setter.

If the domain needs to validate data before any instance can be used, design validation placement to match the actual materialization path.

### 6.2. Invoking Setters via Property Access

When metadata requires property access, assignment may invoke a setter. This path is useful when the setter accurately represents an isolated update.

However, a setter should not assume that all other properties have already been populated. Except for the applicable identifier rule, you should not depend on a fixed assignment order among the remaining fields.

For example, a setter checking `startDate <= endDate` may encounter an intermediate state when the other date has not yet been assigned. For multi-property invariants, a constructor receiving all relevant data usually expresses the constraint more clearly.

### 6.3. Using Withers for Immutable Properties

A wither accepts a new value and returns a new object instead of mutating the current object:

```java
public ImmutableProduct withId(Long id) {
    return new ImmutableProduct(id, this.name);
}
```

If the mapper recognizes and uses a wither, it must continue operating on the returned object. Ignoring the new object loses the update.

The method name and signature must match how the mapping recognizes withers. An arbitrary method named `changeIdentifier` is not automatically treated as a wither just because it also creates a copy internally.

### 6.4. Creating Copies via the Persistence Constructor

In some cases, an immutable property is updated by creating a copy through the persistence constructor. This path requires that the creator and metadata can supply the required state for the new object.

You cannot conclude that every `final` field is written via reflection or that every immutable object populates automatically without issue. If a property must receive a value after the creator but has no valid update path, the model configuration may fail to materialize.

An easy-to-reason-about design is to supply all persistent state directly in the creator, or provide a wither conforming to the contract for any state that must be added afterward.

## 7. Immutable Example: The Final Instance May Be a Copy

### 7.1. Identifier Not Yet in the Persistence Constructor

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public final class ImmutableProduct {

    @Id
    private final Long id;

    private final String name;

    @PersistenceCreator
    public ImmutableProduct(String name) {
        this(null, name);
    }

    private ImmutableProduct(Long id, String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        this.id = id;
        this.name = name;
    }

    public ImmutableProduct withId(Long id) {
        return new ImmutableProduct(id, this.name);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

The example chooses the constructor taking `name` to make the two phases clear. The private constructor receiving full state is used by the wither to create copies; it is not the creator selected by annotation for this read.

### 7.2. Object Transformation Flow

With data `id = 101L`, `name = "Ballpoint pen"`, you can picture:

```text
Instantiation phase:
  P1 = new ImmutableProduct("Ballpoint pen")
  P1: id = null, name = "Ballpoint pen"

Identifier population phase:
  P2 = P1.withId(101L)
  P2: id = 101L, name = "Ballpoint pen"

Result:
  return P2
```

`P1` and `P2` are two different objects. `P1` is not mutated. The mapper must keep the reference `P2` as the current instance and return `P2` upon completion.

Illustrated manually in Java:

```java
ImmutableProduct first = new ImmutableProduct("Ballpoint pen");
ImmutableProduct ready = first.withId(101L);

// first.getId() is still null.
// ready.getId() is 101L.
// first != ready.
```

This code snippet only explains the behavior of a wither. In an actual read, the module's converter and property accessor perform the invocation and retain the new object.

### 7.3. Withers Must Preserve Unchanged State

A buggy wither can accidentally lose existing values:

```java
// Design flaw: loses the product's existing name.
public ImmutableProduct withId(Long id) {
    return new ImmutableProduct(id, "Unknown name");
}
```

The new object has the identifier but no longer reflects the source data accurately. For classes with multiple fields, each copy operation must preserve the values that are not being changed.

Correct population is not merely "managing to write a field"; it must also preserve state established by the creator or earlier steps.

## 8. When the Constructor Receives Complete Data

### 8.1. Updates After the Constructor Are Not Always Needed

A model can receive all persistent state upon creation:

```java
package com.example.catalog;

public record ProductSnapshot(Long id, String name, int quantity) {

    public ProductSnapshot {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must not be negative");
        }
    }
}
```

In a module and result type that support record mapping, the canonical constructor is the entry point receiving the components. If `id`, `name`, and `quantity` are all the state to be materialized and all are resolved through the creator, those properties do not remain for separate population.

This does not invalidate the two-phase model. Phase two simply has no work to do in this case.

The record above illustrates object structure. Using it as a stored domain type or result DTO, how the identifier is recognized, and how queries map to it still require appropriate module metadata/configuration. Declaring a record does not automatically turn it into a valid entity for every datastore or a projection supported by every query.

### 8.2. Multi-Property Invariants Should Be Checked Together

Suppose a domain has `minPrice` and `maxPrice`, with the constraint `minPrice <= maxPrice`. When both pass through the constructor, validation can evaluate the complete state:

```java
public record PriceRange(int minPrice, int maxPrice) {

    public PriceRange {
        if (minPrice > maxPrice) {
            throw new IllegalArgumentException("minPrice must not exceed maxPrice");
        }
    }
}
```

If the same check were placed in each setter, the setter invoked first could see the default value of the other property and reject an otherwise valid record.

A constructor receiving full data eliminates dependency on population order. In return, the creator must be able to resolve all parameters; missing data or invalid historical data must have a clear handling strategy.

### 8.3. A Full Constructor Is Not a Universal Requirement for Every Domain

There is no need to turn every class into a record or immutable type just to avoid population. A mutable model remains appropriate when the access strategy and object lifecycle are clearly designed.

The questions to answer are: after the creator runs, what state is already present, what state is still missing, and is the update path for the missing parts valid? Answering these three points evaluates a concrete model better than choosing a style out of habit.

## 9. Missing Values, `null`, and Intermediate States

### 9.1. Java Defaults Differ from Mapping Rules

After `new Product("Ballpoint pen")`, `quantity` is `0` because the `int` field was not assigned by the constructor. However, if the source data lacks `quantity`, the final result cannot be inferred from that Java rule alone.

Depending on the module, converter, and target type, a missing value may be handled by skipping assignment, resolving to `null`, converting to some value, or raising an error. You should clearly distinguish absent data from data with a `null` value if the datastore supports that distinction.

In particular, a primitive creator parameter cannot accept `null` the way a reference type can. A reference parameter can accept `null` at the Java language level, though the constructor may reject it due to domain constraints.

Do not rely on the claim that "the framework always fills in defaults automatically" when designing schemas or migrating legacy data.

### 9.2. A Constructor Can Reject Data Right in the First Phase

With `Product(String name)`, data with an empty `name` is rejected inside the constructor. In that case, there is no resulting instance to continue population successfully.

If the error occurs in `setQuantity(-1)`, the initial instance may already exist and the identifier may have been assigned, yet conversion still fails. An incomplete instance must not be returned as if the read succeeded.

Both errors may surface at the repository call site, but they originate at different points:

| Stage | Example cause | Process state |
|---|---|---|
| Argument resolution | Missing parameter name metadata | Creator could not be invoked |
| Creator value conversion | String cannot be parsed to required numeric type | Valid instance not yet created |
| Inside constructor/factory | Initial invariant violated | Creator failed |
| Property population | Setter rejected data | Intermediate instance existed |
| Copy creation | Invalid copy wither/creator | No complete result yet |

Exception names and wrapper classes depend on the module. When diagnosing, look for the deepest root cause and the relevant property or creator rather than reading only the outermost repository exception.

### 9.3. Do Not Let an Incomplete Instance Escape

A constructor or setter should not register `this` into a shared cache, publish business events based on full state that does not yet exist, or invoke logic assuming the object is already fully materialized.

If post-read/post-conversion processing is needed, use an appropriate extension point provided by the module, or execute it at the application layer after receiving the complete result. Check when a specific callback is invoked and whether it is allowed to replace the instance.

These two phases describe how an object is constructed; they do not establish transactions, make legacy data valid automatically, or replace business validation.

## 10. Pseudocode for Understanding the Mechanism

The snippet below is **pseudocode**, not runnable Java API code:

```text
metadata = metadataOf(targetType)
creator = selectPersistenceCreator(metadata)

arguments = resolveCreatorArguments(source, creator, metadata)
current = invokeCreator(creator, arguments)

remaining = persistentPropertiesNotSuppliedByCreator(metadata, creator)

if identifier is in remaining:
    idValue = readAndConvert(source, identifier)
    current = assignOrCopy(current, identifier, idValue)
    remove identifier from remaining

for each property in remaining:
    value = readAndConvert(source, property)
    current = assignOrCopy(current, property, value)

return current
```

Four points are worth noting:

1. `remaining` comes from metadata, not every field appearing in the Java source file.
2. Properties already received by the creator are not included in the normal reassignment loop.
3. `assignOrCopy` may keep the same instance or replace it, so always retain the latest result.
4. The pseudocode does not specify ordering among remaining properties and does not fully describe references, conversions, or module-specific callbacks.

In the actual infrastructure, a property accessor may hold the current instance internally. When access produces a copy, the caller needs to retrieve the object back from the accessor rather than continuing to use the old reference. API details differ from the pseudocode, but the requirement to keep the right resulting instance remains the same.

## 11. Relation to Other Spring Data Abstractions

### 11.1. Repositories and Queries Do Not Determine All Aspects of Object Construction

A repository defines the data access contract. Derived queries, declared queries, or custom fragment queries may route results through different conversion paths depending on the module and return type.

Therefore, when a method returns `Product`, you need to know which converter or provider materializes `Product`. If a method returns a DTO/projection, inspect the creation path for that result type rather than assuming entity rules apply unchanged.

A correctly generated query that returns data from the datastore is still not enough to guarantee that constructor execution or property population will succeed.

### 11.2. Pagination and Sorting Are Separate Responsibilities

`Pageable` and `Sort` describe how to fetch, limit, or order results. They do not provide constructor parameter names and do not decide which fields are populated via setters.

A page of data can fail during conversion simply because one record contains a value invalid for the persistence constructor. Distinguish query/pagination failures from materialization failures of an element in the page.

### 11.3. Auditing Is Not a Mechanism to Automatically Fill All Missing Data on Read

Do not assume a property such as `createdAt` that is missing in stored data will be filled automatically by auditing during materialization. Auditing is tied to lifecycle callbacks supported by the module; it does not replace data reading rules or schema migration.

When auditing or saving adds values to an immutable object, creating copies and retaining the resulting object remain important concerns. However, that is a different state-update context from the datastore read example in this article.

### 11.4. Transient Properties Are Excluded from Normal Persistent Population

A property identified by metadata as transient is not treated as a persistent property to be fetched from storage. Its value may come from a constructor, field initializer, computation, or custom application logic.

Do not place a required transient property into a persistence constructor and assume it will receive a value from the datastore. The creator still needs a valid resolution strategy for every parameter.

## 12. Performance and Optimization Limits

Spring Data infrastructure may use optimized instance-creation/property-accessor mechanisms or fall back to reflection, depending on the model, access permissions, and runtime environment.

Do not infer that the framework always uses reflection or can always generate accessors for every class. Class structure constraints, visibility/accessibility, and runtime conditions can alter the concrete mechanism used.

A constructor receiving complete state can reduce population operations. Immutable objects with multiple copy steps can introduce extra allocations. However, there is no fixed performance ratio applicable across all datastores, object graphs, and workloads.

First ensure the model is constructed correctly. Optimize only after measuring real cost, while preserving invariants and mapping semantics.

## 13. How to Analyze a Domain Class Yourself

When encountering a new class, you can sketch a short table before diving deep into converters:

| Property | Persistent? | In creator? | If not yet present, updated via what? |
|---|---|---|---|
| `id` | Yes | No | Field access in mutable example; wither in immutable example |
| `name` | Yes | Yes | Not reassigned during normal population |
| `quantity` | Yes in `Product` | No | Setter because property access is configured |
| Derived/transient state | Depends on metadata | Depends on design | Not fetched from datastore by default |

Then check in order:

1. Which creator is actually selected, and why?
2. Can parameter names/types be resolved from metadata and data?
3. Which invariants does the creator establish?
4. Which properties remain after the creator?
5. Does the identifier need separate population?
6. Is the update path for each property genuinely supported by the mapping?
7. Does any step create a new object requiring the new reference to be retained?
8. What happens with missing data, `null`, or invalid historical data?

This is a way to read a model, not a requirement to add setters for every field or a no-arg constructor to every class.

## 14. Hands-On Exercises

### Exercise 1: Trace a Partially Mutable Object

In a module with appropriate object mapping, use the `Product` class from section 4 with data `id = 101L`, `name = "Ballpoint pen"`, `quantity = 12`.

Set breakpoints in the constructor and `setQuantity`, then read through the repository. Record the field values immediately after the constructor and when the setter runs. Confirm that `name` is already present from the creator and `quantity` is assigned in the later phase.

Next, change the `quantity` data to `-1`. Confirm that the error occurs during population via the setter and observe how the root cause is wrapped by the module.

### Exercise 2: Prove Setters Are Not Called by Default

Keep the setter with validation, but change the configuration to field access as supported by the module. Read the data again and observe whether the setter is still called.

The goal is to show that the mere presence of a setter does not determine the mapping path. After the experiment, restore an appropriate design that protects invariants; do not keep invalid data just to avoid read errors.

### Exercise 3: Trace an Immutable Instance

Use `ImmutableProduct` from section 7. Set breakpoints in the persistence constructor and `withId`.

Observe the instance created by the first constructor, the instance returned by the wither, and the final instance received by the read caller. Verify that the identifier is present in the result and `name` is preserved across the copy.

If the test module or configuration does not use the expected wither path, inspect the actual metadata and converter before concluding that the general mechanism does not work.

### Exercise 4: Move State into the Creator

Try a result type that supports a constructor taking all of `id`, `name`, and `quantity`, such as a record in a supporting module.

Compare with `Product`: which properties still require separate population, and where does invalid-data validation move? The results should show that the population phase can have no remaining operations when the creator already receives complete state.

## 15. Key Takeaways

- Instantiation selects and invokes a creator to obtain the initial instance; population completes the remaining persistent properties.
- Metadata governs how data, creator arguments, identifiers, and property access paths are connected.
- Properties already supplied through the creator do not need reassignment during normal population.
- Identifiers are prioritized when population is needed, but this does not create a general order for all properties and does not automatically resolve every object cycle.
- Setters are not called by default; field access, property access, and immutable updates have different semantics.
- Withers or copying mechanisms can produce new instances, so the latest resulting object must be retained.
- A creator receiving complete state can leave the population step with no work while enabling multi-property invariant checks.
- Concrete materialization capabilities depend on the module/converter/provider; the common repository abstraction does not erase those differences.
