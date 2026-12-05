# @PersistenceCreator and Handling Multiple Constructors

In the **Object Instantiation and Properties** chapter of Spring Data Commons, a key question is: when reading stored data, which constructor must the framework use to recreate the domain object?

A class may have a convenience constructor for the application, a full constructor for rehydrating state, and also a no-arg constructor. Java distinguishes them by signature when source code invokes them directly. A data mapper needs a different rule to choose the instantiation entry point. `@PersistenceCreator` declares that choice in Spring Data mapping infrastructure that supports this mechanism.

This lesson focuses on Java, how a constructor or static factory is chosen, and how data values are bound to parameters. Spring Data Commons provides shared abstractions; actual object creation also depends on the datastore module. In particular, do not infer that this annotation replaces a JPA provider's entity creation rules.

## 1. Two Different Needs: Creation vs. Rehydration

Suppose an application manages an item with these properties:

| Property | Meaning |
| --- | --- |
| `id` | Stored identifier |
| `sku` | Item SKU code |
| `price` | Current price |
| `discontinued` | Whether the item has been discontinued |

When creating a new item, the application may only need:

```java
new CatalogItem("BOOK-001", new BigDecimal("125000"));
```

The convenience constructor sets `id` to `null` and `discontinued` to `false`. That is a policy for creating a new item.

When reading an existing item back, the mapper must preserve state from the datastore, including the stored `id` and `discontinued` value. Rehydration must not treat the object as a brand-new item.

```text
Creating new in application:
    sku + price → new object with business defaults

Reading back from datastore:
    id + sku + price + discontinued → existing state
```

The two paths may share some data validation, but they do not necessarily have the same inputs or the same side effects. That is why a well-designed domain class may still need multiple constructors.

## 2. The Annotation That Identifies the Instantiation Point

The annotation used in this lesson is:

```java
import org.springframework.data.annotation.PersistenceCreator;
```

It can be placed on:

- The constructor used to rehydrate the object.
- A static factory method selected as the instantiation point.

The annotation is not a constructor invocation. It is metadata for infrastructure that uses Spring Data's creator mechanism.

When application code explicitly writes:

```java
new CatalogItem("BOOK-001", price);
```

Java still calls the constructor matching the arguments in that expression. `@PersistenceCreator` on another constructor does not redirect Java `new` calls.

Similarly, the annotation does not turn a domain object into a Spring bean, does not ask the container to auto-inject all constructor parameters, and does not automatically generate database queries.

## 3. Creator Selection Rules in the Java Model

For Spring Data Commons object mapping, the selection order can be read as the following steps:

1. If a static factory method is annotated with `@PersistenceCreator`, use that factory.
2. If the class has only a single constructor, use that constructor.
3. If there are multiple constructors and exactly one constructor is annotated with `@PersistenceCreator`, use the annotated constructor.
4. If the type is a Java record, use the record's canonical constructor.
5. If a no-arg constructor exists, use that constructor; remaining constructors are not chosen in this branch.

The steps are evaluated in order. The no-arg constructor branch does not mean it wins over a creator explicitly chosen in an earlier step.

| Class shape | Choice to understand |
| --- | --- |
| Single constructor, no annotation | That sole constructor can be used |
| Multiple constructors, one constructor has `@PersistenceCreator` | The annotated constructor |
| Multiple constructors, unannotated, has a no-arg constructor | No-arg constructor is the fallback branch |
| Java record with canonical constructor and convenience constructor, no custom creator | Canonical constructor per the record branch |
| One annotated static factory | The factory is chosen under the corresponding priority branch |
| Multiple constructors, unannotated, no matching selection path | Do not expect the framework to guess intent |

Do not infer that the framework selects the longest constructor, the first constructor written in the file, or the constructor with the most name-matching parameters. Those criteria do not replace the creator selection rules.

This article describes Java only. Kotlin has rules involving primary constructors, default parameters, and other language features; do not apply the table above verbatim to every Kotlin class.

## 4. Complete Example with Two Constructors

The following example illustrates the read path for modules using Spring Data mapping, such as Spring Data MongoDB or Spring Data JDBC. Repository configuration, converters, and concrete storage types must still match the chosen module.

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

import java.math.BigDecimal;
import java.util.Objects;

public final class CatalogItem {

    @Id
    private final String id;

    private final String sku;
    private final BigDecimal price;
    private final boolean discontinued;

    // Path for creating new instances in application code.
    public CatalogItem(String sku, BigDecimal price) {
        this(null, sku, price, false);
    }

    // Path for rehydrating from stored state.
    @PersistenceCreator
    public CatalogItem(
            String id,
            String sku,
            BigDecimal price,
            boolean discontinued) {
        this.id = id;
        this.sku = Objects.requireNonNull(sku, "sku must not be null");
        this.price = Objects.requireNonNull(
                price, "price must not be null");
        this.discontinued = discontinued;
    }

    public String getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isDiscontinued() {
        return discontinued;
    }
}
```

The annotated constructor receives all immutable properties. The mapper does not need to use the creation constructor and then try to mutate `final` fields that already received different defaults.

Suppose after reading and type conversion, the logical data has these values:

```text
id           = "item-42"
sku          = "BOOK-001"
price        = 125000
discontinued = true
```

This describes property values, not a required physical format in MongoDB or an SQL table.

The desired result is equivalent in state to calling:

```java
new CatalogItem(
        "item-42",
        "BOOK-001",
        new BigDecimal("125000"),
        true);
```

The `discontinued = true` state must be preserved. The two-parameter constructor remains useful for creating new items in application code, but it is not the creator selected to rehydrate from data.

This example focuses on the read path. Assigning generated IDs when writing an immutable object has additional requirements regarding ID types, copy methods, or the module's property update mechanism; the creator-selection annotation does not solve all write requirements by itself.

## 5. Constructor Parameters Must Connect to Properties

Selecting the right constructor only answers "which instantiation point to invoke". The framework must also know which value goes into each parameter.

With the constructor:

```java
@PersistenceCreator
public CatalogItem(
        String id,
        String sku,
        BigDecimal price,
        boolean discontinued) {
    // Assign corresponding state.
}
```

the names `id`, `sku`, `price`, and `discontinued` represent domain properties to retrieve from mapped data.

### 5.1. Retain Parameter Name Metadata

For regular Java constructors, configure compilation to retain parameter names, for instance using the `-parameters` flag in the appropriate build configuration. If bytecode only exposes names like `arg0` and `arg1`, binding parameters to properties may not work as expected.

`@ConstructorProperties` is also a way to declare parameter name metadata for a constructor when appropriate:

```java
import java.beans.ConstructorProperties;

@PersistenceCreator
@ConstructorProperties({"id", "sku", "price", "discontinued"})
public CatalogItem(
        String id,
        String sku,
        BigDecimal price,
        boolean discontinued) {
    this.id = id;
    this.sku = sku;
    this.price = price;
    this.discontinued = discontinued;
}
```

The snippet above illustrates metadata; in an actual class, retain your designed data validations. The list of names in `@ConstructorProperties` must match the exact parameter order.

Do not rely on code working in the IDE to conclude that the release build always includes the same metadata. Compiler configuration between test and release environments must be consistent.

### 5.2. Property Names Need Not Equal Physical Storage Names

Suppose the Java property is `price`, mapped to a field or column `unit_price` via a module-specific annotation. The constructor usually still accepts a parameter tied to the domain property `price`; mapping metadata is responsible for connecting that property to its datastore representation.

Do not rename the parameter to `unit_price` just because the stored column or field has that form. Likewise, MongoDB and JDBC mapping annotations should not be treated as a single shared annotation across all modules.

### 5.3. Data Types Must Be Convertible

Correct parameter name metadata does not automatically convert an arbitrary value to the desired type. For example, to pass into `BigDecimal price`, the converter must be able to produce a `BigDecimal`-compatible value from the stored representation.

Distinguish three groups of issues:

| Issue group | Example |
| --- | --- |
| Creator selection | Multiple constructors exist without specifying the rehydration path |
| Parameter binding | Cannot tell which property parameter `arg0` corresponds to |
| Value conversion | Cannot convert stored value into the parameter type |

Adding `@PersistenceCreator` only directly expresses creator selection. It does not fix parameter name metadata or type conversion rules.

## 6. Using a Static Factory as the Creator

Sometimes a clearly named factory fits better than a public constructor. For the same `CatalogItem` class, you can switch to the following factory:

```java
@PersistenceCreator
public static CatalogItem restore(
        String id,
        String sku,
        BigDecimal price,
        boolean discontinued) {
    return new CatalogItem(id, sku, price, discontinued);
}
```

This is an **alternative** to annotating the full constructor in the previous section: remove `@PersistenceCreator` from the constructor when choosing the factory as the rehydration path. Keeping a single clear selection path is easier to maintain than annotating multiple entry points at once.

The name `restore` merely expresses intent to human readers. The annotation is what advertises the factory to the persistence infrastructure. Naming a method `restore` or `fromDatabase` without an appropriate recognition mechanism does not automatically make it a creator.

A factory for rehydration should:

- Return an object of the exact mapped type.
- Accept parameters with sufficient metadata to connect to properties.
- Restore required data without discarding historical state.
- Avoid network calls, sending notifications, or calling back into repositories just to complete object creation.

A factory is static, so it does not rely on the framework instantiating the class first to call it. The annotation does not turn an arbitrary instance method into an equivalent factory.

Parameter metadata must still be ensured when using a static factory. `@ConstructorProperties` applies to constructors, so it is not a direct option to place on a factory method.

## 7. When a No-Arg Constructor Exists

Consider a mutable class:

```java
public class Customer {

    private String id;
    private String name;

    public Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Under the Java selection branch described earlier, when no creator is selected at a higher-priority step and a no-arg constructor exists, the framework may invoke the no-arg constructor and then populate the remaining properties via its mapping mechanism.

If you want to use the full constructor for rehydration, declare the choice explicitly:

```java
@PersistenceCreator
public Customer(String id, String name) {
    this.id = id;
    this.name = name;
}
```

Keeping a no-arg constructor for another tool does not stop you from specifying a creator for Spring Data. However, you must know which tool creates objects in each execution path; other frameworks do not automatically share this rule.

A common maintenance side effect is adding a no-arg constructor and accidentally altering the previously used selection path. Another is adding a convenience constructor to a class that previously had only one constructor. Intentionally annotating the rehydration path avoids depending on the assumption that "the class currently has only one constructor".

## 8. Java Records and the Canonical Constructor

A Java record has a canonical constructor corresponding to its record components:

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;

import java.math.BigDecimal;

public record CatalogSnapshot(
        @Id String id,
        String sku,
        BigDecimal price,
        boolean discontinued) {

    public CatalogSnapshot(String sku, BigDecimal price) {
        this(null, sku, price, false);
    }
}
```

If no custom creator is chosen in a higher-priority step, the canonical constructor is the record's instantiation path under the corresponding rule. The two-parameter constructor does not become the rehydration path simply because it is shorter or more convenient.

There is no need to add `@PersistenceCreator` to every record merely to restate what the canonical constructor already expresses. If there is a special creator requirement, fully evaluate its interaction with declared constructors or factories.

This example illustrates the selection mechanism; it does not promise that every module or every mapping type supports records as entities in the same way. For a DTO projection, using a record must also align with the projection creation mechanism of the module and query type in use.

## 9. Selecting a Creator Does Not Mean Mapping Is Complete

The read process can be pictured as follows:

```mermaid
flowchart TD
    A[Data from datastore] --> B[Read metadata and convert values]
    B --> C[Select constructor or factory]
    C --> D[Bind values to parameters]
    D --> E[Create instance]
    E --> F[Populate properties not yet handled by creator if needed]
    F --> G[Returned object]
```

The diagram shows logical responsibilities; detailed execution order may vary by module.

If the creator only accepts `sku` and `price`, properties like `id` or `discontinued` still must be handled if they are part of the mapping. The annotation does not allow the framework to ignore that data.

For mutable properties, the module can continue assigning via the corresponding property or field access mechanism. For immutable objects, there must be a creation or state-update path supported by the mapping infrastructure. A class with `final` fields lacking a sufficiently informative creator or appropriate copy mechanism may fail to rehydrate properly.

That is why a full constructor often fits immutable models well: required state is passed in up front, rather than asking the mapper to modify an object already constructed with different defaults.

## 10. Boundaries with JPA and Other Frameworks

### 10.1. JPA Entities Are Not Created Solely by This Annotation Rule

Spring Data JPA typically delegates entity creation and management to the JPA provider. Entity constructor requirements, visibility, and proxies must follow JPA rules and the specific provider's capabilities.

Do not write a JPA entity with only a full constructor, add `@PersistenceCreator`, and conclude it replaces the no-arg constructor requirement of standard JPA entity models.

Conversely, a class-based DTO projection in a Spring Data query may use constructor metadata to determine how to instantiate the DTO. That is a different object creation path from a JPA provider materializing an entity; applicability still depends on the module and query form.

### 10.2. Similarly Named Annotations Are Not Interchangeable

| Annotation or mechanism | Primary scope |
| --- | --- |
| `@PersistenceCreator` | Selects creator in supported Spring Data mechanisms |
| `@Autowired` | Selects or supports Spring bean dependency injection |
| `@JsonCreator` | Creates objects when Jackson processes JSON |
| JPA entity constructor | Must satisfy JPA and provider rules |

A class may be used by multiple frameworks, but each framework needs its own appropriate configuration. Placing `@JsonCreator` does not tell Spring Data which constructor to choose, and `@PersistenceCreator` does not configure JSON deserialization.

In legacy code you may encounter `@PersistenceConstructor`. When writing new designs, use `@PersistenceCreator` to declare constructor or factory selection; migrating legacy code still needs to match the Spring Data version in use.

## 11. Missing Data, null, and Business Rules

When historical data lacks a property required by a new constructor, the annotation does not generate a default value matching business intent.

For example, adding `boolean discontinued` to a model requires clear decisions about legacy data:

- Does the datastore already have the corresponding field or column?
- How are missing values and null values represented by the module's converter?
- Will a primitive type receive a valid value to invoke the creator?
- Is a data migration or an intentional converter needed?

Do not rely on a blanket assumption that "for a missing boolean, every module passes false". If using `Boolean` to represent an unknown state, the domain model must also define how to handle that state.

Similarly, `Objects.requireNonNull(price)` in the example will reject data without a price. That is a modeling choice, not an error that can be solved by adding the creator-selection annotation.

When adding invariant checks in a constructor, evaluate existing data too. A new rule meant for creating new products cannot necessarily be applied as-is to all historical data without migration.

## 12. Avoid Side Effects in the Rehydration Path

A creator may be called multiple times when the same record is read again across different queries or workflows. Do not treat each constructor invocation as a business event creating a new aggregate.

Operations prone to causing bugs when placed in a read-time creator include:

- Regenerating an ID even though the data already has an ID.
- Assigning creation time using the current wall clock.
- Resetting state such as `discontinued` back to a creation default.
- Emitting a "product just created" event on every data read.
- Calling a repository to load additional data directly inside the constructor.

If the application needs a creation path that emits events or uses the current time, express it via an explicit business factory or service. The `restore` path can simply reconstruct stored state and enforce invariants truly applicable to that state.

This also makes testing easier: the same input values should rehydrate the same observable state rather than depending on the clock or an external service.

## 13. How to Verify During Integration

A direct call like `new CatalogItem(...)` only tests constructor logic. It does not test Spring Data metadata, parameter name retention, converters, or creator selection rules.

To verify thoroughly, use the real read path of the module in use, via the corresponding repository or mapping converter.

| Scenario | What to observe |
| --- | --- |
| Read data with ID and `discontinued = true` | Preserves the exact stored ID and state |
| Class has an additional convenience constructor | The designated creator is still the path used |
| Using an annotated static factory | The factory is invoked and returns the expected state |
| Build has parameter name metadata | Parameters bind accurately to properties |
| Data missing a required property | Result or error matches the defined policy |
| Data requiring type conversion | Converter produces the creator's input type |
| Immutable object with multiple properties | No property population path contradicts the designed model |
| Class used for DTO projection | The real query path constructs the right DTO |

An important test is using state different from creation defaults. If all test records have `id = null` and `discontinued = false`, you might fail to notice that the rehydration path is accidentally applying new-object defaults.

You do not need to depend on identical exception names across every module. Observe the cause: unable to select creator, unknown parameter name, unable to convert value, or the constructor itself rejecting state.

## 14. Configurations to Avoid

### Annotating Multiple Constructors with the Same Rehydration Intent

`@PersistenceCreator` is not a way to ask the framework to try constructors one by one until one succeeds. Choose one clear path instead of annotating every overload.

### Assuming the Annotation Fixes Parameter Names by Itself

A selected constructor with incomplete metadata can still fail during data binding. Solve creator selection and parameter name metadata as two separate tasks.

### Adding a No-Arg Constructor to Mask Mapping Errors

A no-arg constructor can alter the instantiation path and push the problem into the property population phase. It does not turn an immutable model into a mutable one or fix unsatisfied invariants.

### Placing Service Dependencies into the Persistence Constructor

Creator parameters exist to receive values from data and corresponding mapping metadata. Do not add a `PricingService` and assume Spring will automatically inject the service into each materialized object as it does when creating a Spring bean.

### Using Annotations Instead of Data Migration

If legacy records lack required state, address the schema, data, or converter as appropriate for the module. The creator-selection annotation cannot supply information that does not exist.

## 15. Practice Exercise

A `Subscription` class has properties `id`, `plan`, `startedAt`, and `cancelled`. Initially the application only has constructor `(String plan)` to create a new plan; that constructor sets the current timestamp and `cancelled = false`.

After adding read-back functionality, answer:

1. Why should you not reuse the creation path to rehydrate a cancelled subscription?
2. Which values must the persistence constructor or factory receive?
3. If the class has multiple constructors, how do you declare the creator choice?
4. What metadata must exist to bind Java parameters to properties?
5. If this were a JPA entity, which component's entity creation rules must be checked?

The solution direction is to keep a clear creation path, add a full-state rehydration creator, and annotate it when needed. Preserve `startedAt` and `cancelled` from data, ensure parameter name metadata, and verify through the actual store module. For a JPA entity, evaluate the JPA provider's requirements instead of treating the Commons annotation as a replacement for the provider's materialization mechanism.

When designing a class with multiple constructors, always separate three questions: **which creator is chosen, which data enters each parameter, and what state still needs to be populated after object creation**. `@PersistenceCreator` clarifies the first question; a reliable mapping must answer all three.
