# Java Records and the Canonical Constructor

## 1. Why Do Records Relate to Mapping?

When reading data from a store, Spring Data must create a Java object and supply values for its properties. With a mutable class, the infrastructure can instantiate the object and then assign fields or invoke setters. With a Java record, state components are final and are set through the constructor.

Example:

```java
public record CustomerSummary(String displayName, String email) {
}
```

A record can be created directly like this:

```java
CustomerSummary summary =
        new CustomerSummary("Nguyen An", "an@example.com");
```

There is no need to write setters or a no-arg constructor. The constructor accepting all record components is the key point for Spring Data to reconstruct the object from query results.

In Spring Data Commons, metadata about types, properties, and creators helps the infrastructure determine how to instantiate objects. However, whether a record can be used as a persistent object also depends on the store module, mapper, and actual version.

This lesson uses record syntax finalized in Java 16; the examples can be read targeting Java 17 or later. Choose a compatible JDK and Spring Data version for your running application.

## 2. What Does Java Generate for a Record?

Consider the declaration:

```java
public record CustomerSummary(String displayName, String email) {
}
```

The two components are `displayName` and `email`. Java provides these main members:

- Fields storing state corresponding to each component.
- Accessors `displayName()` and `email()`.
- A canonical constructor with parameters corresponding to the components.
- `equals`, `hashCode`, and `toString` based on record state, unless validly overridden.

Using the accessors:

```java
String name = summary.displayName();
String email = summary.email();
```

Default accessors are not named `getDisplayName()` or `getEmail()`. Therefore, a tool that only supports legacy JavaBeans conventions may not handle records properly. Use a mapping path and version that support records.

### Constraints Affecting Persistence

A record:

- Is a final type.
- Has no default setters.
- Does not automatically have a no-arg constructor.
- Does not allow declaring additional instance fields beyond the state defined by record components.
- May have methods, static fields, static factories, and implement interfaces.
- Cannot be designed like an ordinary mutable entity class that requires the framework to generate a subclass for proxying.

You should not try to "mutate" a record by finding ways to reassign components after instantiation. If data changes, you typically create a new record.

## 3. What Is the Canonical Constructor?

The canonical constructor is the constructor whose parameters fully match the record's component list in the exact order of declaration.

For the record:

```java
public record CustomerSummary(String displayName, String email) {
}
```

the canonical constructor signature is:

```java
public CustomerSummary(String displayName, String email)
```

If no constructor is declared, Java provides the appropriate constructor.

If you write out the full canonical constructor, it must initialize the components' state:

```java
import java.util.Objects;

public record CustomerSummary(String displayName, String email) {

    public CustomerSummary(String displayName, String email) {
        this.displayName =
                Objects.requireNonNull(displayName, "displayName");
        this.email =
                Objects.requireNonNull(email, "email");
    }
}
```

For a public record, the canonical constructor must have matching visibility; you cannot make it private to block external infrastructure from instantiating it while the record remains public.

### Why Is This Constructor Important to the Mapper?

The canonical constructor provides a path to create an object with complete state:

```text
Query result
    → convert values per metadata
    → displayName, email arguments
    → canonical constructor
    → CustomerSummary
```

The mapper does not need to create an empty object and look for setters for every component.

This is why a record fits the constructor-binding model. It does not by itself guarantee that every store or every ORM mechanism supports records as entities.

## 4. Compact Constructor: Same Canonical Constructor, Shorter Syntax

Validation logic can be written using a compact constructor:

```java
import java.util.Objects;

public record CustomerSummary(String displayName, String email) {

    public CustomerSummary {
        displayName =
                Objects.requireNonNull(displayName, "displayName").trim();
        email =
                Objects.requireNonNull(email, "email").trim();

        if (displayName.isEmpty()) {
            throw new IllegalArgumentException(
                    "displayName must not be blank");
        }
    }
}
```

A compact constructor has no explicit parameter list. Inside its body, `displayName` and `email` are the constructor parameters corresponding to the record components.

At the end of successful execution, Java assigns the parameter values into the record fields.

Example:

```java
CustomerSummary summary =
        new CustomerSummary("  Nguyen An  ", " an@example.com ");

System.out.println(summary.displayName()); // Nguyen An
System.out.println(summary.email());       // an@example.com
```

### Things to Remember When Writing a Compact Constructor

- You can validate parameters and reassign parameter variables.
- Do not directly assign `this.displayName = ...` inside a compact constructor.
- Do not call an accessor expecting the field to already hold the parameter value at the start of the body.
- Do not declare an additional explicit canonical constructor with the same signature alongside a compact constructor.

A compact constructor is not an extra constructor dedicated solely to business logic. It is a syntax for declaring the canonical constructor; its logic runs when the mapper uses this constructor to read data.

## 5. Constructor Validation Also Runs When Loading Data

Suppose the compact constructor rejects blank names:

```java
public CustomerSummary {
    if (displayName == null || displayName.isBlank()) {
        throw new IllegalArgumentException(
                "displayName must not be blank");
    }
}
```

The rule applies not only to code like:

```java
new CustomerSummary("", "an@example.com");
```

It can also cause loading an old record with a blank `displayName` to fail.

### Three Cases to Distinguish

| Case | What happens in constructor | Consequence to consider |
| --- | --- | --- |
| Creating a new object in application | Validates business input data | Can reject invalid requests |
| Loading old data from store | Validates previously stored data | Can cause queries to fail due to historical data |
| Building DTO from query result | Validates selected or computed data | Can reject results containing null from joins or expressions |

If instantiation fails, the mapper may wrap the cause in a mapping exception such as `MappingInstantiationException`. Inspect the root cause rather than jumping to the conclusion "records are not supported".

### Normalization Also Changes Observed Data

If the compact constructor trims the name automatically, the object after reading may differ from the raw string in the store.

Reading and saving back can cause data to be normalized even when the business layer did not intentionally edit the name. Only place such logic in the constructor when that is an intentional part of the model.

You should not use the constructor to call other repositories, send network requests, or perform side effects. The constructor may be invoked for many objects in a single query and must fit the data rehydration process.

## 6. How Spring Data Sees Records During Instantiation

In mapping implementations that support records, the canonical constructor is the record's primary default instantiation path. Usually there is no need to add `@PersistenceCreator` merely to confirm this obvious constructor.

You can picture the read flow:

1. The store returns data.
2. The converter decodes and converts values.
3. Metadata identifies the properties and the creator to use.
4. Property values are passed into constructor parameters.
5. The constructor creates the complete record.
6. Post-read processing steps, if the module has any, continue on the created object.

### 6.1. Property Names and Store Names

Canonical constructor parameter names correspond to record components. These names describe Java properties and do not necessarily match column or field names in the store.

Example:

```text
Field name in store: display_name
Java property name:  displayName
Constructor param:   displayName
```

A mapper that supports renaming annotations performs the mapping between store names and Java properties before constructing the object.

Do not arbitrarily rename constructor parameters to column names just to "match SQL", because a record constructor must conform to the valid record structure.

### 6.2. Parameter Order Is Not an Arbitrary Column Order

Java defines canonical constructor order according to the order of record components.

However, the mapper should not be understood as "take the first column and pass it to the first parameter" for every read path. Binding may be based on metadata, property names, aliases, or query-specific rules.

With a DTO constructor expression, the order of expressions in the query must match the invoked constructor. Distinguish the two mechanisms instead of inferring one universal rule for every query type.

### 6.3. Parameter Name Metadata

Constructor mapping for ordinary classes may rely on parameter name information supplied by compilation or annotations.

Records also carry metadata about their components, and record-supporting paths can leverage this information. Do not assume every record must add `@ConstructorProperties` or be solved via `-parameters`.

If you encounter a parameter-resolution error, check the version, projection kind, actual mapper, and compiled artifact. Do not apply an ordinary-class workaround to a record before identifying the cause.

## 7. Additional Constructors and Business Factories

A record may have additional constructors, but any such constructor must delegate to another constructor of the same record so that full state is ultimately initialized.

```java
public record CustomerSummary(String displayName, String email) {

    public CustomerSummary(String displayName) {
        this(displayName, null);
    }
}
```

In this example:

- The two-parameter constructor is the canonical constructor.
- The one-parameter constructor is a convenience constructor.
- If the canonical constructor forbids a null email, the convenience constructor above is no longer valid in behavior.

For a record supported by the mapper, do not add a no-arg constructor just out of a belief that persistence always needs an empty object.

### A Creation Factory Is Not the Same as a Persistence Creator

Example factory:

```java
public static CustomerSummary withoutEmail(String displayName) {
    return new CustomerSummary(displayName, null);
}
```

This can be an application business API. It does not automatically become the creator Spring Data uses to rehydrate stored data.

The `@PersistenceCreator` annotation expresses creator selection when explicit configuration is needed under a supported mechanism. Do not place this annotation on a factory simply because the factory has a readable name.

In particular, a creation factory might:

- Set the ID to null.
- Assign default status.
- Ignore an existing timestamp or version.
- Accept only partial data.

Such behaviors are usually unsuitable for reading back an existing record.

If you want to change the creator, check creator-discovery rules for your version and module, and ensure the rehydration path preserves all persistent state.

## 8. Example Record as a Document in Spring Data MongoDB

This section illustrates a module that supports record mapping. Do not treat it as an entity template applicable unchanged to every store.

### 8.1. Model

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("customers")
public record CustomerDocument(
        @Id String id,
        @Field("display_name") String displayName,
        String email,
        boolean active) {

    public CustomerDocument {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "displayName must not be blank");
        }

        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException(
                    "email must not be blank");
        }
    }

    public static CustomerDocument newCustomer(
            String displayName,
            String email) {
        return new CustomerDocument(null, displayName, email, true);
    }

    public CustomerDocument withId(String newId) {
        return new CustomerDocument(
                newId,
                displayName,
                email,
                active);
    }

    public CustomerDocument deactivate() {
        return new CustomerDocument(
                id,
                displayName,
                email,
                false);
    }
}
```

Notable points:

- `id` is allowed to be null to represent a new object before the store assigns an ID.
- Required properties are validated in the compact constructor.
- `display_name` is the store field name, while the Java property remains `displayName`.
- `newCustomer` serves new creation and is not annotated as a persistence creator.
- `withId` returns a new record, preserving the remaining components.
- `deactivate` also creates a new object without mutating the existing one.

Annotations placed on record components can be propagated by Java to corresponding generated members according to annotation targets. Still, the mapper's ability to use that metadata must align with the module version.

### 8.2. Repository

```java
package com.example.customer;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<CustomerDocument, String> {
}
```

Assume the application has configured Spring Data MongoDB and detects this repository.

### 8.3. Always Use the Return Value from save

```java
CustomerDocument draft =
        CustomerDocument.newCustomer(
                "Nguyen An",
                "an@example.com");

CustomerDocument saved = repository.save(draft);

System.out.println(saved.id());
```

With an immutable model, the infrastructure may need to create a new instance when assigning an auto-generated ID or updating persistence-managed properties.

The `withId` method provides a copy path for the ID when the module's accessor infrastructure recognizes and uses this mechanism. Another mapping path may reconstruct the object through the constructor.

In all cases, calling code should use the instance returned by `save`. Do not expect the `draft` variable to be mutated in place:

```java
// Do not use this approach to get post-save state.
repository.save(draft);
String id = draft.id();
```

To update business state:

```java
CustomerDocument inactive = saved.deactivate();
CustomerDocument persisted = repository.save(inactive);
```

You cannot assign directly:

```java
// Invalid for a record.
// saved.active = false;
// saved.setActive(false);
```

### 8.4. Null ID Differs from Missing Required Data

Do not mechanically enforce "every component must be non-null".

A store-assigned ID may need to be null prior to the first save. Auditing timestamps or versions may also be absent when the application first creates a new object.

Conversely, a name or email may be a mandatory business invariant.

Design constructors around the object's real lifecycle, including creation, rehydration, and receiving data supplied by the store or callbacks. Records do not automatically provide separate initialization phases just because a field is persistence metadata.

## 9. Records as DTO Projections

Records often fit query results containing only a subset of data:

```java
package com.example.customer;

public record CustomerSummary(
        String displayName,
        String email) {
}
```

Example extending the repository above:

```java
package com.example.customer;

import org.springframework.data.repository.CrudRepository;

import java.util.List;

public interface CustomerRepository
        extends CrudRepository<CustomerDocument, String> {

    List<CustomerSummary> findByActiveTrue();
}
```

This is an example of a class-based projection, applicable when the module and version support the corresponding query path.

The canonical constructor tells the mapper that the DTO needs `displayName` and `email`. No setters are required to build the result.

### 9.1. A DTO Is Not an Abbreviated Entity You Can Save Arbitrarily

`CustomerSummary` has no ID and does not hold the full state of `CustomerDocument`. It is a different result type.

Avoid:

1. Querying only a subset of document fields.
2. Constructing an entity record with missing or default values.
3. Saving that entity back as if it held complete data.

Depending on the store, saving can lose or overwrite unloaded data. A separate DTO clearly expresses a read-only result.

### 9.2. Pagination and Sorting

When a module supports projections combined with pagination, you can declare forms like:

```java
Page<CustomerSummary> findByActiveTrue(Pageable pageable);
```

This is an alternative or additional declaration with an appropriate signature, importing Spring Data's `Page` and `Pageable`.

The canonical constructor only determines how each DTO element is built. It does not generate a count query by itself or make the store support every pagination mechanism.

Sort property names must still match the query model, such as `displayName`; do not turn them into `"displayName()"` just because a record accessor has parentheses when called in Java.

### 9.3. JPA DTO Projections Differ from JPA Entities

A record can be used as a DTO in a suitable constructor expression:

```jpql
select new com.example.customer.CustomerSummary(
    c.displayName,
    c.email
)
from Customer c
where c.active = true
```

Here `Customer` is a separate JPA entity; `CustomerSummary` is the result object created via constructor.

Do not conclude from this that a record itself can directly replace a standard JPA entity. Records are final, lack a default no-arg constructor, and do not meet the requirements of ordinary JPA entity models.

If a provider supports records as embeddables or via another extension mechanism, verify the specific provider's capabilities and version separately. DTO support does not imply entity support.

## 10. Missing Data, null, and Default Values

Records do not automatically resolve mismatches between schemas and Java models.

### 10.1. Adding a New Component

Suppose the old model was:

```java
public record CustomerSummary(String displayName, String email) {
}
```

New model:

```java
public record CustomerSummary(
        String displayName,
        String email,
        String preferredLanguage) {
}
```

You must decide what old query results or old documents supply for `preferredLanguage`.

You can set an intentional default:

```java
public CustomerSummary {
    if (preferredLanguage == null) {
        preferredLanguage = "vi";
    }
}
```

This default only helps if the mapping path can pass null to the parameter. If the query, converter, or schema fails before invoking the constructor, the logic inside the constructor never gets a chance to run.

Adding a component also changes the canonical constructor and can affect query projections, callers, and compatibility across application versions.

### 10.2. Primitives and Wrappers

Compare:

```java
public record AccountFlags(boolean enabled) {
}
```

with:

```java
public record AccountFlags(Boolean enabled) {
}
```

`boolean` cannot represent null. `Boolean` can represent an "unknown" or "no data yet" state.

Do not assume a missing or null store field always converts to `false`. Conversion and constructor binding may reject the value or apply module-specific rules.

Actively choose among:

- Schema guarantees a value is always present.
- Wrapper allows representing missing data.
- Converter or constructor provides an explicitly designed default.

For quantities, monetary amounts, and timestamps, also distinguish "no data" from `0` or an arbitrary default timestamp.

### 10.3. Queries with Joins or Expressions

A DTO record with a required component may receive null when a query uses an outer join. A compact constructor forbidding null will then cause DTO instantiation to fail.

Expression data types must also match the constructor. For example, numeric aggregate results may require specific conversion; you cannot rely solely on the component name matching an alias.

## 11. Records Are Only Immutable at the Reference Structure Level

Record components are final, yet the referenced objects themselves may still be mutable.

Example:

```java
import java.util.List;

public record OrderSnapshot(String orderNumber, List<String> tags) {
}
```

Calling code could retain an external list and mutate it after creating the record. The `tags` reference stays unchanged, while the list contents change.

You can prevent this with a defensive copy:

```java
import java.util.List;
import java.util.Objects;

public record OrderSnapshot(String orderNumber, List<String> tags) {

    public OrderSnapshot {
        Objects.requireNonNull(orderNumber, "orderNumber");
        tags = List.copyOf(
                Objects.requireNonNull(tags, "tags"));
    }
}
```

`List.copyOf` produces an unmodifiable list that rejects null elements. If store data contains a null inside the list, the constructor may fail on load.

This is still not a deep copy of every element. If a list contains mutable objects, the internal state of elements can still be mutated.

When using a record as a value object or query result DTO, examine component types as well, not just the `record` keyword.

## 12. Equality, IDs, and Data Versions

By default, a record's `equals` and `hashCode` are based on all components.

With `CustomerDocument`:

```java
CustomerDocument before =
        new CustomerDocument(null, "Nguyen An", "an@example.com", true);

CustomerDocument after =
        new CustomerDocument("id-1", "Nguyen An", "an@example.com", true);
```

These two records are not equal because their IDs differ.

Similarly, changing the `active` status produces a different value under default equality.

This suits many DTOs and value objects, yet may differ from the expectation that "two entities with the same ID are considered the same entity".

Think carefully when:

- Using a persistent record as a map key or set element.
- Comparing objects before and after `save`.
- Caching results by whole-object equality.
- Adding a version or timestamp component.
- Overriding equality according to a specific domain rule.

Records save boilerplate, but they do not automatically define identity semantics for aggregates.

## 13. Relation to Auditing, Read-Only Properties, and Query by Example

### 13.1. Auditing and Store-Managed Properties

If a record has `createdAt`, `updatedAt`, or `version`, the infrastructure needs a way to produce an object with updated values.

Check how the module supports updating immutable objects: constructor, wither, or a callback returning a new instance. Simply adding auditing annotations does not prove every record–store combination works.

Likewise, a read-only component may be passed to the constructor when loading from the store yet excluded on writes in annotation-supporting mappings. That does not mean the constructor is allowed to omit that parameter altogether.

Do not forbid null in the constructor if the valid lifecycle includes a stage before the store or auditing supplies the property.

### 13.2. Query by Example

A probe for Query by Example is also an object that must be validly constructed. Records do not need a no-arg constructor to serve as a probe, yet mandatory constructor validation can make expressing partial search criteria awkward.

Examples:

- The constructor requires non-null email, whereas the search only filters by name.
- Primitive components carry default values even when the user did not intend to filter by them.
- Constructor string normalization alters the probe before the matcher processes it.

If properties not participating in criteria must be ignored, configure the matcher according to the module's capabilities. Do not relax all invariants of your domain record just to accommodate a search form.

A separate request DTO and an explicit query-building step often express search needs better in that case.

## 14. Appropriate Verification Scenarios

### 14.1. Testing Constructor Logic

Construct records directly to verify:

- Valid data is preserved or normalized properly.
- Nulls and invalid values follow the defined policy.
- Creation factories supply intended defaults.
- Copy methods preserve all remaining components.
- Collections are protected to the required immutability level.

These checks only verify Java logic. They do not prove the mapper uses the canonical constructor properly.

### 14.2. Testing Reads from the Store

Use a real store or suitable integration environment:

1. Prepare a record whose field name differs from the Java name if the model uses a renaming annotation.
2. Read through the repository or template in use.
3. Confirm components receive the right values.
4. Confirm constructor validation or normalization behaves as expected.
5. Test a record missing a newly added field.
6. Test a record with an invalid null and observe the root error cause.

Do not use only data created through the valid record itself, as doing so can miss compatibility issues with historical data.

### 14.3. Testing Save and Projections

For a persistent record:

1. Create a new object with an unassigned ID.
2. Call `save` and keep the returned result.
3. Check the updated ID and metadata.
4. Read back to verify authoritative persisted data.
5. Create a copy changing one property and save.
6. Check that unchanged properties remain intact.

For a DTO projection:

1. Select only the data needed by the DTO.
2. Check that names or aliases and value types match the constructor.
3. Check results containing null from valid query scenarios.
4. If paginated, check page contents and metadata per store capabilities.

Do not use the success of a DTO projection as proof that persistent records are also supported.

## 15. Common Errors

| Symptom | Possibilities to check | Remediation |
| --- | --- | --- |
| Mapper cannot create record | Version or mapping path unsupported, or creator not recognized | Identify actual mapper and dependency versions |
| Instantiation fails even though constructor was found | Validation, null, or conversion failure | Inspect root cause and input data |
| Setter required in a processing path | Infrastructure using mutable bean mechanism or not recognizing record | Choose constructor-mapping path or change model type |
| Record reads from store but cannot be created new | Constructor forbids null ID or metadata before save | Redesign invariants around persistence lifecycle |
| ID remains null after calling save | Code uses old instance or immutable update path unsuitable | Use returned instance and check ID generation mechanism |
| DTO missing data despite matching store field name | Java name, alias, and store name confused | Check renaming metadata and query type |
| Convenience constructor causes confusion | Creation factory/constructor treated as persistence creator | Separate intents and inspect selected creator |
| Old data fails to load after adding component | Schema, defaults, or nullability unhandled | Plan compatibility and migration |
| Collection inside record still mutates | Record only protects component reference | Defensive copy and review element mutability |
| Record works as DTO but not as JPA entity | Confusing constructor projection with entity lifecycle | Keep proper JPA entity and use record for DTO |

## 16. Hands-On Exercise

Build a `BookDocument` record for a store module that supports records, with:

- An ID that may be absent before the first save.
- A mandatory title.
- A publication year with a clear policy when data is missing.
- A tag list protected against external list mutation.
- A copy method to change the title.

Then create a `BookSummary` DTO record containing only the title and publication year.

Tasks:

1. Identify the canonical constructor of each record.
2. Write a compact constructor with intentional validation.
3. Separate the creation factory from the stored-data rehydration path.
4. Save a new object and use the returned instance.
5. Read the record back to verify constructor binding.
6. Prepare historical data missing the publication year and verify the policy.
7. Query `BookSummary` using a projection mechanism supported by the module.
8. Explain why the DTO needs no setters and why that is not enough to conclude a record is a valid entity for every store.

The exercise is complete when you can distinguish three concerns: Java's record structure, the creator used by Spring Data, and the store module's concrete persistence capabilities.

The canonical constructor is the path that establishes a record's complete state. A compact constructor lets you add validation while keeping that same creation path. When using records with Spring Data, design constructors for both new and loaded data, use the instance returned after save, and pick the right record role for the store.
