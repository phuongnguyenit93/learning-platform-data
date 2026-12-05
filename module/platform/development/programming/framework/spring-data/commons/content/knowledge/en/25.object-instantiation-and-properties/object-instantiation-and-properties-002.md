# Rules for Selecting a Constructor or Static Factory

In the **Object Instantiation and Properties** chapter of **SPRING_DATA_COMMONS**, this article explains how Spring Data selects the object creation entry point when mapping stored data back into the domain model. The focus is on constructors, static factories, and the `@PersistenceCreator` annotation.

Understanding these rules helps you design immutable objects, avoid unintended constructor selection, and distinguish creator-selection errors from missing input data errors. This is the foundation for properly reading query results from a repository, even when querying, pagination, or sorting has already succeeded.

## 1. Scope: Which Object Mapping Mechanism Is Creating the Object?

The mechanism presented here applies to Spring Data modules that implement their own object mapping, such as MongoDB and Spring Data Relational. Spring Data JPA delegates entity mapping to the JPA provider; do not apply these rules verbatim to JPA entities. This scope is stated in [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

In this article, a **creator** is the constructor or static factory used to instantiate an object from stored data. It differs from:

- A constructor explicitly called by application code using `new`.
- A constructor selected by Spring IoC to inject a bean.
- A creator chosen by a JSON library when reading a request.
- A business factory called by the application to create a new record.

The Java examples are standalone models designed to illustrate the rules. For actual reading or writing, you still need a store module, converter configuration, mappings, and corresponding data. Examples using `record` require a JDK that supports Java records.

## 2. Creator Selection Order for a Java Class

For typical cases, the order described in [Spring Data Commons object creation rules](https://docs.spring.io/spring-data/commons/reference/object-mapping.html) is:

| Order | Condition | Selected creator |
| --- | --- | --- |
| 1 | Exactly one static factory annotated with `@PersistenceCreator` | That static factory |
| 2 | Only a single constructor exists | That single constructor |
| 3 | Multiple constructors exist and exactly one constructor is annotated with `@PersistenceCreator` | The annotated constructor |
| 4 | The type is a Java record | The canonical constructor |
| 5 | A no-arg constructor exists | The no-arg constructor; other constructors are ignored |

This table assumes a valid creator configuration. Annotating multiple candidates is not a way to ask the mapper to automatically pick the best match.

The following examples are designed separately to analyze each branch. Do not combine all constructors and annotations from these examples into a single class.

## 3. Single Constructor: Usually No Selection Annotation Needed

Suppose an object stores customer information:

~~~java
package com.acme.mapping;

import java.time.Clock;
import java.time.Instant;

import org.springframework.data.annotation.Id;

public final class CustomerSnapshot {

    @Id
    private final String id;
    private final String displayName;
    private final Instant createdAt;

    public CustomerSnapshot(
            String id,
            String displayName,
            Instant createdAt) {
        this.id = id;
        this.displayName = displayName;
        this.createdAt = createdAt;
    }

    public static CustomerSnapshot register(
            String id,
            String displayName,
            Clock clock) {
        return new CustomerSnapshot(
                id,
                displayName,
                clock.instant()
        );
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

The class has one constructor accepting `id`, `displayName`, and `createdAt`. The `register` method is not annotated as a persistence creator, so its presence does not take away the constructor's role.

In this design, the two object creation paths serve different purposes:

| Call path | Source of createdAt |
| --- | --- |
| Application calls `register(..., clock)` | Timestamp chosen by business logic via Clock |
| Mapper rehydrates object | Value already stored and converted to Instant |

If a saved snapshot has `createdAt` from last month, reading it back must not overwrite it with the current time. The business factory and the rehydration path are clearly separated to prevent that discrepancy.

All final fields receive values from the constructor. This makes post-instantiation state easy to control, though it does not by itself satisfy the parameter name metadata requirement; section 8 covers that requirement.

## 4. Multiple Constructors: Specifying the Constructor for Persistence

A convenience constructor for business logic may not take all persisted state:

~~~java
package com.acme.mapping;

import org.springframework.data.annotation.PersistenceCreator;

public final class BookingSnapshot {

    private final String id;
    private final String status;
    private final int seats;

    public BookingSnapshot(String id, int seats) {
        this(id, "PENDING", seats);
    }

    @PersistenceCreator
    public BookingSnapshot(String id, String status, int seats) {
        this.id = id;
        this.status = status;
        this.seats = seats;
    }

    public String getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public int getSeats() {
        return seats;
    }
}
~~~

With data `id = "B-7"`, `status = "CONFIRMED"`, `seats = 2`, the three-parameter constructor represents the proper rehydration path: preserving `CONFIRMED` instead of applying the default `PENDING`.

The annotation does not make the two-parameter constructor disappear. Java code can still call it to create a new booking according to application conventions.

The metadata of the selected constructor is represented by Spring Data as `PreferredConstructor`; this API distinguishes a constructor explicitly selected via `@PersistenceCreator` from a no-arg constructor. See [PreferredConstructor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PreferredConstructor.html).

### What Not to Infer from Parameter Count

Suppose a class has two constructors:

~~~java
public BookingSnapshot(String id, int seats) { /* ... */ }

public BookingSnapshot(String id, String status, int seats) { /* ... */ }
~~~

If the annotation is omitted, you should not assume the three-parameter constructor will be chosen simply because it is longer or its parameter names appear to match the data more closely.

Once a design has multiple instantiation paths, explicitly decide which one is for stored data. The creator-selection annotation expresses that decision directly in source code.

Another option is to keep a single full constructor and turn business variations into unannotated static factories. This keeps the number of constructors more stable as use cases grow.

## 5. Static Factory: Marking a Clearly Named Rehydration Path

A static factory lets you express an instantiation path by method name rather than only by parameter list:

~~~java
package com.acme.mapping;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

import org.springframework.data.annotation.PersistenceCreator;

public final class TaskSnapshot {

    private final String id;
    private final String state;
    private final Instant createdAt;

    private TaskSnapshot(
            String id,
            String state,
            Instant createdAt) {
        this.id = Objects.requireNonNull(id, "id");
        this.state = Objects.requireNonNull(state, "state");
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    @PersistenceCreator
    public static TaskSnapshot rehydrate(
            String id,
            String state,
            Instant createdAt) {
        return new TaskSnapshot(id, state, createdAt);
    }

    public static TaskSnapshot open(String id, Clock clock) {
        return new TaskSnapshot(id, "OPEN", clock.instant());
    }

    public String getId() {
        return id;
    }

    public String getState() {
        return state;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

In this design:

- `rehydrate` receives existing state, preserving the values to be restored.
- `open` encodes the rule for creating a new task: initial state is `OPEN`.
- The private constructor centralizes field assignments and null checks.

The name `rehydrate` is simply chosen by the application. Its persistence creator role comes from the annotation, not from a list of names such as `of`, `from`, or `create`.

Spring Data has a dedicated metadata type `FactoryMethod` to represent a factory used when mapping data into an object. See [FactoryMethod API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/FactoryMethod.html).

### Do Not Turn a Rehydration Factory into a Creation Use Case

Suppose a stored task has state `DONE`. If the rehydration factory always returns:

~~~java
return new TaskSnapshot(id, "OPEN", Instant.now());
~~~

then reading has lost the original state and timestamp, even though the object was created successfully.

The rehydration path should focus on restoring state and checking truly necessary invariants. It should not emit notifications, invoke payment services, or write a new record merely because the object was materialized.

Rehydration can happen repeatedly for the same data: once for a list view, once for a detail view, or in a background job. Side effects inside a creator become coupled to read frequency rather than an explicit business action.

## 6. No-Arg Constructor: A Fallback Branch with Its Own Consequences

Consider a mutable type with two constructors and no selection annotation:

~~~java
package com.acme.mapping;

public class MutableContact {

    private String id;
    private String displayName;

    public MutableContact() {
    }

    public MutableContact(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

According to the fallback branch in the table, the mapper picks the no-arg constructor. The two-parameter constructor is not chosen just because it appears to accept more complete state.

Immediately after the no-arg constructor finishes, `id` and `displayName` do not yet hold data. Completing the object depends on the mapper's property population step and the module's access rules.

This example shows how a seemingly minor change can affect the instantiation path: a class originally had only the two-parameter constructor, and later a no-arg constructor was added for another library. The creator model is now different from before.

Depending on requirements, you can choose one of these directions:

- Annotate the full constructor with `@PersistenceCreator`.
- Keep a single persistence constructor and use factories for business variations.
- Intentionally use the no-arg path with a mutable model and suitable property population mechanism.

Do not add an empty constructor as a blanket fix for every mapping error. If the real issue is parameter names, type conversion, or missing data fields, an empty constructor may simply shift the failure to another step.

## 7. Java Records: Understanding the Role of the Canonical Constructor

A record has a canonical constructor matching all record components:

~~~java
package com.acme.mapping;

public record ItemSnapshot(
        String id,
        String label,
        long revision) {

    public ItemSnapshot(String id, String label) {
        this(id, label, 0L);
    }
}
~~~

The record above adds a convenience constructor, yet no constructor or factory is annotated to replace the default path. The canonical constructor still receives all of `id`, `label`, and `revision`.

If stored data has `revision = 8`, the two-parameter constructor is no reason for the mapper to replace it with `0`.

If you define a compact canonical constructor, its body still runs when the canonical constructor is invoked:

~~~java
package com.acme.mapping;

public record LabelSnapshot(String id, String label) {

    public LabelSnapshot {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }
    }
}
~~~

If legacy data contains a blank label, the new rule in the compact constructor can cause reads to fail. This is a consequence of model validation, not evidence that a record must have an empty constructor.

When changing invariants on a record or immutable class, evaluate historical data. You may need migration, a policy for handling invalid data, or a compatible model version.

The record rules in this article do not replace Kotlin-specific rules. Kotlin has primary constructors and default parameter mechanisms; do not extrapolate Kotlin default behavior directly to Java.

## 8. Selecting a Creator and Binding Parameter Values Are Two Separate Problems

A correctly selected creator can still fail to be invoked if the mapper cannot resolve its inputs.

You can separate the read process into a chain of responsibilities:

~~~text
Data from store
  → identify property and convert value
  → resolve value for each creator parameter
  → invoke selected constructor or static factory
  → populate remaining properties if needed
~~~

The diagram is a model for explaining responsibilities, not a guarantee that every converter executes the exact same internal sequence.

### 8.1. Use Domain Property Names as the Connection Point

For a property `displayName`, the creator parameter should be named `displayName`. If the column or field name in the store differs from the Java name, the module's mapping metadata is responsible for connecting the two sides.

Example specific to Spring Data Relational:

~~~java
package com.acme.mapping;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("customer_profile")
public final class CustomerProfileRow {

    @Id
    private final Long id;

    @Column("display_name")
    private final String displayName;

    public CustomerProfileRow(Long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

In this model, the `display_name` column is mapped to the Java property `displayName`. The constructor parameter continues to use the Java name `displayName`; do not rename it to `display_name` just to match the column name.

The `@Column` annotation in the example belongs to Spring Data Relational, not `jakarta.persistence.Column`. Its scope and mapping semantics are described in [Spring Data JDBC Mapping](https://docs.spring.io/spring-data/relational/reference/jdbc/mapping.html).

Similarly, if a document module uses an annotation to rename a field, use that module's specific annotation and rules.

### 8.2. Parameter Name Metadata Must Exist After Compilation

Seeing clean names in Java source does not prove the runtime can read those names.

For regular Java classes, configure compilation to retain parameter names via the `-parameters` flag. This matters for both constructors and static factories that rely on parameter names. Apply it to the artifact containing the domain model, even if the model comes from a separate library.

Another option for constructors is providing `@ConstructorProperties`:

~~~java
package com.acme.mapping;

import java.beans.ConstructorProperties;

public final class NamedSnapshot {

    private final String id;
    private final String displayName;

    @ConstructorProperties({"id", "displayName"})
    public NamedSnapshot(String storedId, String label) {
        this.id = storedId;
        this.displayName = label;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

The annotation list describes the correspondence in order: the first parameter binds to `id`, the second binds to `displayName`. This is naming metadata, not a directive to choose one constructor among several.

`@ConstructorProperties` applies only to constructors; do not place it on a static factory. See [Java ConstructorProperties](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/java/beans/ConstructorProperties.html).

For the `rehydrate` factory in section 5, retaining method parameter name metadata is the appropriate choice. Avoid names like `arg0` or `value1` and expecting the mapper to know which property they belong to.

### 8.3. Creator Parameters Are Not Arbitrarily Injected Dependencies

Under the `@PersistenceCreator` contract, parameters must correspond to persistent properties or have an explicit value source such as `@Value` where supported. See [PersistenceCreator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/PersistenceCreator.html).

Therefore, do not annotate the following business factory and expect `Clock` to be injected like in a service:

~~~java
// Unsuitable sketch if clock is not a mapped property:
//
// @PersistenceCreator
// public static TaskSnapshot open(String id, Clock clock) {
//     return new TaskSnapshot(id, "OPEN", clock.instant());
// }
~~~

A `Clock` bean present in the application context does not automatically become the argument value for this creator parameter.

If you use a `@Value` expression, verify the syntax and data source for your specific module. This article does not require expressions to resolve creator selection.

## 9. Missing Data, null, and Input Types

You must distinguish at least three situations:

| Situation | Question to resolve |
| --- | --- |
| Cannot find property name for parameter | Are parameter name metadata and persistent property model correct? |
| Property exists but data source provides no value | How do the query, historical data, and converter policy handle it? |
| Value exists but cannot be converted to parameter type | Are stored type, converter, and Java type compatible? |

For example, a creator accepts `Instant createdAt`, but the store contains an unparseable string. Adding `@PersistenceCreator` cannot fix malformed timestamp data.

If a creator requires a non-null value and calls `Objects.requireNonNull`, null data will cause instantiation to fail. Do not interpret every error thrown by a constructor as "Spring Data could not find the constructor".

For primitives like `long revision`, null cannot be passed like a regular Java reference. Do not assume every mapper replaces a missing field with zero. Behavior depends on the value source and the module's converter.

For a query returning only partial data, check whether the result type still demands parameters that were not provided. A dedicated DTO for a list screen usually expresses fewer fields more cleanly than half-rehydrating an aggregate that requires full state.

Nor should you assume a field's default initializer value is always preserved. If the constructor or property population step receives a value from data, the initializer in source code may not determine the final outcome.

## 10. Annotations Commonly Confused by Role

| Annotation or mechanism | Role to distinguish |
| --- | --- |
| `@PersistenceCreator` | Specifies the creator for supported Spring Data mapping mechanisms |
| `@ConstructorProperties` | Describes mapping of constructor parameters to property names |
| `@Autowired` | Related to Spring bean dependency injection |
| `@Bean` | Registers an object in the Spring application context |
| `@JsonCreator` | Related to how Jackson instantiates objects |
| `@Id` | Marks the identifier in mapping, does not select a constructor |

A class may be used by multiple frameworks, but that does not mean those frameworks share the same creator selection algorithm.

If a JSON library requires adding a constructor or annotation, check whether that change affects Spring Data's selection. Sometimes separating transport DTOs from persistence models keeps the two contracts from interfering with each other.

Similarly, constructors generated by code-generation tools are still part of the compiled class. When enabling constructor generation features, evaluate the actual count and annotations of compiled constructors, not just the handwritten source.

## 11. Do Not Declare Conflicting Creators

The following configurations should be fixed in design:

- Two constructors both annotated with `@PersistenceCreator`.
- Multiple static factories annotated on one type with no single choice.
- Annotating an instance method and treating it as a static factory.
- A creator with a parameter unrelated to the persistent model and no valid value source.
- A factory that does not return a valid instance of the type being rehydrated.

Do not rely on method declaration order in the file, alphabetical method names, or reflection order to resolve such configurations.

If a class has both a constructor and a static factory annotated, clarify and simplify the designation so readers see one intentional rehydration path. There is no need to rely on a confusing combination of annotations when one clear creator meets the requirement.

Beyond selecting a creator, the mapper also needs the ability to access and invoke it at runtime. Visibility restrictions, inner class structures, or the Java module system can be separate issues. Do not equate "ineligible for generated accessor optimization" with "cannot be mapped at all"; nor should you broaden visibility everywhere as a cure-all.

## 12. The Creator Must Preserve the Meaning of Stored Data

A technically valid creator can still be wrong from a business perspective.

Consider a stored order snapshot:

~~~text
id        = ORD-24
status    = PAID
createdAt = a point in time from the past
~~~

A sound rehydration path must preserve the `PAID` status and original timestamp unless the system has an explicit data transformation policy.

Operations to scrutinize carefully in a rehydration constructor or factory include:

- Regenerating identifiers.
- Resetting status to a new-object default.
- Recomputing creation time from the current clock.
- Recording the creator user from whoever is currently reading the data.
- Applying new rules incompatible with historical data.
- Producing side effects outside object instantiation.

Auditing has its own lifecycle and per-module configuration. Do not use a creator as a substitute for auditing infrastructure, because reading an object back is not equivalent to creating a new object in the datastore.

Creator selection also does not determine the new-entity detection strategy, optimistic locking, or insert/update semantics. Those are separate responsibilities even though they may use the same model metadata.

## 13. How to Diagnose Errors by Responsibility Layer

When a repository operation fails to read an object, you can follow this sequence:

1. Identify which module actually materializes the result type.
2. List all actual constructors and static factories on the class.
3. Determine the expected creator using the rules table.
4. Inspect annotations and parameter name metadata of that creator.
5. Cross-check each parameter against persistent properties and mapped storage names.
6. Check source data along with type conversions.
7. Check exceptions thrown by the constructor or factory code itself.
8. If instantiation succeeded, inspect the remaining property population step separately.

Do not rely only on the outermost error message. Exceptions can be wrapped; the inner cause reveals whether it was missing parameter names, failed conversion, or a violated domain invariant.

Derived query methods, pagination, or sorting determine how the result set is fetched. They do not make an invalid constructor valid. If a query returns the right data yet fails to instantiate the object, fix the mapping contract at the model layer.

For JPA, fall back to the JPA provider's rules and corresponding entity mappings instead of adding `@PersistenceCreator` by guesswork.

## 14. Scenarios to Verify When Applying

The table below is a verification checklist for learners, not test results run by this article:

| Model | What to confirm when reading through an actual mapper |
| --- | --- |
| One constructor and one unannotated business factory | Data goes through the persistence constructor |
| Two constructors, one annotated | Saved values are not replaced by defaults from the convenience constructor |
| One annotated static factory | The rehydration factory is used and receives the right properties |
| Mutable class with empty constructor and full constructor | No-arg path and property population step work as expected |
| Record with a convenience constructor | Stored revision is preserved when canonical constructor is used |
| Column name differs from property name | Value is mapped into the right Java parameter |
| Historical data missing fields or containing null | Error behavior or compatibility policy matches requirements |
| Multiple annotated creators | Ambiguous configuration is caught without depending on accidental ordering |

Calling `new CustomerSnapshot(...)` directly only tests the Java constructor. Calling `TaskSnapshot.rehydrate(...)` directly only tests the factory body. Those calls do not prove the mapper selects the right creator.

To confirm the framework's selection, read a representative record through the converter or repository of the module in use. Test data should have non-default status and timestamps to catch accidental calls to a creation path.

## 15. Hands-On Exercise: Separate Creation from Rehydration

Design `SubscriptionSnapshot` with four properties: `id`, `planCode`, `status`, `activatedAt`.

Requirements:

1. The business path for creating a new subscription sets the initial status according to application rules.
2. The rehydration path preserves the stored status and timestamp.
3. Only one explicit persistence creator designation exists.
4. Every rehydration parameter originates from its corresponding persistent property.
5. Do not put a service or repository into the creator parameter list expecting injection.
6. When adding a convenience constructor, explain whether it alters creator selection.

Use sample data with status `ACTIVE` and an activation timestamp in the past to verify. If reading it back produces the initial status or current timestamp, fix the rehydration path rather than treating successful instance creation as correct.
