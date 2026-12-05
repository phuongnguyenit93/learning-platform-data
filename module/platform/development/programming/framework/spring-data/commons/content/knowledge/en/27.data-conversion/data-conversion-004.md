# SimpleTypeHolder and Store Native Data Types

## 1. The Problem: When Should the Mapper Stop Inspecting a Java Type?

In the **Data Conversion** chapter of **SPRING_DATA_COMMONS**, `SimpleTypeHolder` helps explain a foundational mapping decision: should a value be handled as a single unit of data, or should it be further explored into properties?

Consider the following model:

```java
record EmailAddress(String value) {}

class Customer {
    String id;
    EmailAddress email;
    Address address;
}

class Address {
    String street;
    String city;
}
```

The application might want to store `email` as a string, while storing `address` as a structure containing `street` and `city`. However, the fact that `EmailAddress` only has a single property does not automatically decide that it must be stored as a string. The mapper needs to know the mapping boundary and the corresponding conversion mechanism.

`SimpleTypeHolder` provides type classification information to Spring Data's mapping infrastructure. It does not turn `EmailAddress` into `String` by itself, does not register encoders for the driver, and does not determine the database schema.

After this lesson, you should be able to distinguish:

- Simple types for mapping versus types directly supported by the store or driver.
- Declaring a type as simple versus providing a converter for that type.
- The shared type list in Commons versus the actual configuration of each store module.
- How to keep the mapping context, custom conversions, and persisted data consistent.

## 2. Three Conceptual Layers to Separate Clearly

### 2.1. Domain Java Types

These are the types the application uses to express business concepts: `EmailAddress`, `Money`, `OrderId`, `Address`, or an aggregate like `Customer`.

A value object can be very small yet still be a complex type to the mapper. Conversely, an object containing internal structure can be treated by a module as a single unit of data because the store has a specialized mechanism for handling it.

Therefore, criteria such as "immutable", "is a record", "has only one field", or "has no setter" are not enough to conclude that a type is simple.

### 2.2. Simple Types in the Mapping Infrastructure

A simple type is a type configured to be treated as a single value at the mapping boundary under consideration. The mapping context typically does not need to build persistent entity metadata for that type itself.

`SimpleTypeHolder` answers the classification question via the method:

```java
boolean isSimpleType(Class<?> type)
```

This result is information for other components. It does not carry data records, column names, property paths, or value conversion functions.

The word "simple" describes how the mapping infrastructure treats the type, not an assertion that the value's internal structure is always simple.

### 2.3. Store or Driver Native Types

A native type is a representation that the store, data format, or driver can accept according to its contract. Clarify which layer is being discussed:

- Relational databases have column types; JDBC drivers have binding and Java value reading rules.
- MongoDB stores data as BSON; the driver has corresponding types and codecs.
- Redis works with Redis data structures; the application layer also needs conventions for value encoding and object mapping.

A type recognized as simple by Commons is not guaranteed to be stored directly by every driver in the representation the application wants. Conversely, a driver-specific type may need the store module to add it to the simple types set.

| Concept | Question answered | Typically involved components |
| --- | --- | --- |
| Domain type | What type does the business logic want to express the value with? | Application model |
| Simple type | Does the mapper need to inspect this type as a persistent entity? | `SimpleTypeHolder`, mapping context |
| Conversion | How is a value converted from source type to target type? | Converter, custom conversions, conversion service |
| Storage representation | How is the data ultimately written and read? | Store module, driver, codec or serializer, schema |

The layers are related to each other, but a configuration at one layer does not automatically replace the contract of another layer.

## 3. What Does `SimpleTypeHolder` Provide?

The class resides in the package:

```java
import org.springframework.data.mapping.model.SimpleTypeHolder;
```

Two key operations when learning the API are using the default holder and creating a holder with additional custom types:

```java
import java.util.Set;
import org.springframework.data.mapping.model.SimpleTypeHolder;

class SimpleTypeDemo {

    record EmailAddress(String value) {}

    public static void main(String[] args) {
        SimpleTypeHolder defaults = SimpleTypeHolder.DEFAULT;

        SimpleTypeHolder domainTypes = new SimpleTypeHolder(
                Set.of(EmailAddress.class),
                true
        );

        System.out.println(defaults.isSimpleType(String.class));
        System.out.println(defaults.isSimpleType(EmailAddress.class));
        System.out.println(domainTypes.isSimpleType(EmailAddress.class));
        System.out.println(domainTypes.isSimpleType(String.class));
    }
}
```

In this standalone example, the expected output is:

```text
true
false
true
true
```

`EmailAddress` is a domain type defined by the example; the default holder does not automatically have a specific rule for it. The second holder has this type added and still preserves the defaults thanks to the `true` argument.

The example uses record syntax and `Set.of`; when applying it, choose a Java version suitable for your project. This illustrates the classification API, not a complete persistence configuration.

### 3.1. Meaning of `registerDefaults`

With the constructor:

```java
new SimpleTypeHolder(customTypes, registerDefaults)
```

`customTypes` is the set of additional types; `registerDefaults` decides whether to register the holder's default set.

In a typical extension scenario, `true` expresses the intent to keep the default set and add the application's types. Using `false` does not mean "take the store's configuration and add my types." Nor is it a guarantee that every type outside the passed-in set will return `false`, because the recognition logic also includes class-type rules.

Do not use `registerDefaults = false` to build a replacement holder for the store module's entire configuration without clearly understanding the contract that module requires.

### 3.2. The Default Holder Is Not Every Database's Type List

`SimpleTypeHolder.DEFAULT` is a shared starting point in Commons. It is not a registry of every BSON, SQL, driver, or extended data type of each database management system.

Do not copy a default list into business code and treat it as a fixed contract across all versions. For a specific type, check the actual holder of the active configuration and the corresponding conversion path.

### 3.3. Type Classification Is Not Simply a Class Name Check

Recognition may evaluate type relationships and built-in rules, not just compare a class name against a list of strings. Therefore, declaring an overly broad supertype can cause many subtypes to also be recognized as simple.

A dangerous example:

```java
SimpleTypeHolder tooBroad = new SimpleTypeHolder(
        Set.of(Object.class),
        true
);
```

An overly broad declaration defeats the purpose of the mapping boundary: many domain objects that should have their properties inspected could be treated as single values. Register specific types for which the application has a clear conversion strategy.

## 4. Where Does the Holder Participate in the Mapping Process?

A data write path can be understood through the following conceptual diagram:

```mermaid
flowchart TD
    A[Domain property value] --> B{Matching custom write path?}
    B -->|Yes| C[Convert to target representation]
    B -->|No| D{Does mapper treat type as simple?}
    D -->|Yes| E[Apply store module value handling]
    D -->|No| F[Inspect metadata and map properties]
    C --> G[Store driver or write mechanism]
    E --> G
    F --> G
```

This is a mental model, not a method call order guaranteed across every module. Each mapper may place conversion, collection handling, map handling, or special value processing steps at different positions.

Two effects to remember:

1. **At the metadata layer:** a type treated as simple usually does not need to become a separate persistent entity in the mapping context.
2. **At the value layer:** the mapper still needs to know how to bring the value to a representation that the store's write mechanism accepts.

A holder can help the mapper decide to stop inspecting properties, but it does not produce an `email.value()` operation to persist data. Conversely, a converter instantiated as a Java object but not yet registered in the mapping infrastructure does not produce any persistence change either.

### Collections and Maps Must Be Evaluated Structurally

You cannot simply ask "is `List` simple?" and conclude how the entire collection property is persisted. Mappers typically have dedicated handling for containers and continue examining element types or values.

For `List<EmailAddress>`, you must determine how each `EmailAddress` is converted, how the collection is represented, and what store limits apply. For `Map<String, EmailAddress>`, there are also rules about keys, target structure, and queries.

`SimpleTypeHolder` takes `Class<?>`; it does not by itself describe a property's full generic information or replace container metadata.

## 5. Full Intent Example: Storing `EmailAddress` as a String

Suppose the application's storage contract is:

| Direction | Source type | Target type | Desired representation |
| --- | --- | --- | --- |
| Write | `EmailAddress` | `String` | Email value in a single field or column |
| Read | `String` | `EmailAddress` | Restore value object from stored data |

### 5.1. Defining the Value Object

```java
import java.util.Objects;

public record EmailAddress(String value) {

    public EmailAddress {
        Objects.requireNonNull(value, "email must not be null");

        if (value.isBlank()) {
            throw new IllegalArgumentException("email must not be blank");
        }
    }
}
```

The rule above only checks for non-null and non-blank; it is not a full email format validator. The example preserves the input string as-is to focus on the conversion contract.

### 5.2. Converter for the Write Direction

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class EmailAddressWriteConverter
        implements Converter<EmailAddress, String> {

    @Override
    public String convert(EmailAddress source) {
        return source.value();
    }
}
```

The converter receives the value object and returns a string. The `@WritingConverter` annotation specifies intent for the direction from the application model to the storage representation.

### 5.3. Converter for the Read Direction

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class EmailAddressReadConverter
        implements Converter<String, EmailAddress> {

    @Override
    public EmailAddress convert(String source) {
        return new EmailAddress(source);
    }
}
```

Each snippet containing a `public` class needs to be placed in its corresponding Java file if implemented in a project. The code snippets in this lesson illustrate the concepts; the current task does not create those Java files.

Read/write annotations help avoid ambiguous inference, especially when both the source type and target type could be considered suitable store types. Annotations do not automatically make a converter discovered and registered in every configuration.

### 5.4. Registering into the Right Module's Conversion Infrastructure

The two converters must be supplied to the custom conversions mechanism actually accepted by the active Spring Data module. Modules have their own configuration APIs; no single bean can be assumed to be the right configuration for every store.

A sensible implementation workflow is:

1. Identify the module performing persistence and the mapper used by the repository.
2. Register the converters in that module's custom conversions mechanism.
3. Preserve the conversions and simple types provided by the module.
4. Let the mapping context and mapper use a consistent conversion configuration.
5. Verify actual written data, reading back, and query parameter values.

Do not assume that merely adding a converter to the conversion service used for HTTP binding or declaring an arbitrary `Converter` bean is enough for the repository to use it. Converter discovery depends on configuration and module.

### 5.5. Relationship with `CustomConversions`

`CustomConversions` is the Commons infrastructure directly involved with conversion pairs and simple types. When there is a writing converter from a domain type to an appropriate storage type, the custom conversions infrastructure can add that domain type to the effective simple types set.

This means metadata and the conversion path can be built from the same configuration. It reduces the risk of the mapper inspecting the internals of a value object that was intentionally meant to be stored as a single value.

The following snippet only illustrates how to observe the holder from a `CustomConversions` object **already configured by the module**:

```java
import org.springframework.data.convert.CustomConversions;
import org.springframework.data.mapping.model.SimpleTypeHolder;

public final class ConversionMetadata {

    public static boolean treatsEmailAsSimple(
            CustomConversions customConversions) {

        SimpleTypeHolder holder = customConversions.getSimpleTypeHolder();
        return holder.isSimpleType(EmailAddress.class);
    }
}
```

You cannot conclude that every converter, in every direction, makes either the source type or target type simple. For example, having only a reading converter `String -> EmailAddress` does not provide a write path `EmailAddress -> String`.

A `true` result from the method above also only confirms metadata classification. It does not prove that the repository is using that exact configuration instance, that the driver accepts the target representation, or that read-back data satisfies business rules.

## 6. What Happens If You Only Add a Simple Type Without Adding a Converter?

Consider this configuration in isolation:

```java
SimpleTypeHolder holder = new SimpleTypeHolder(
        java.util.Set.of(EmailAddress.class),
        true
);
```

This configuration states that the holder recognizes `EmailAddress` as simple. It contains no logic to extract `value`, produce a string, or reconstruct the value object.

If the driver or mapper has no way to handle that type, errors may occur at the conversion, binding, or write stage. The specific message depends on the module. Some systems have fallback mechanisms or additional codecs, so the symptoms can also vary.

There are two valid strategies depending on context:

- **Convert during mapping:** provide converters between the value object and a type supported by the module/store.
- **Use native handling or driver codecs:** ensure the driver can handle the type and the mapper actually passes the value to that mechanism.

Registering a driver codec does not automatically ensure Spring Data's mapping context treats that type as simple. Similarly, registering a simple type does not automatically register a driver codec. If combining both layers, verify both.

## 7. Why Must Each Store's Configuration Be Preserved?

Commons provides shared abstractions, while store modules define concrete mapping. A module's capabilities cannot be inferred solely from the fact that it also uses `Repository` or `CrudRepository`.

| Context | What to determine before choosing a target type |
| --- | --- |
| Relational stores via JDBC/R2DBC modules | Column types, dialect, driver, and binding/reading contract |
| Document stores like MongoDB | BSON representation, mapper, driver-specific types, and codecs |
| Key-value stores like Redis | Encoding conventions, data structures, and how the mapper organizes properties |
| Persistence via JPA | Mapping/conversion mechanisms of the JPA provider, such as attribute converters when appropriate |

For Spring Data JPA specifically, do not take a simple types configuration recipe from another module and assume it will control JPA entity property mapping. The JPA provider is responsible for many conversion and mapping decisions at that layer.

### 7.1. A Structured Type Can Still Be a Single Unit to the Mapper

A document or driver-specific value may contain internal structure. The store module can still treat it as a single value at a certain boundary because it already knows how to hand it over to the driver.

This does not mean every internal property becomes a persistent property of the domain model. Queryability of nested paths still depends on actual representation, metadata, and the module's query mapping mechanism.

### 7.2. Avoid Replacing the Store's Simple Types Set with a Custom Set

A common configuration mistake is creating a holder solely from Commons and a few application types, then replacing the entire holder used by the module. This approach can erase recognition of store-specific types.

Symptoms can include a previously working driver type starting to be inspected as a domain object, unexpected metadata appearing, or new mapping errors.

Prefer the extension point provided by the module to add conversions and preserve existing configuration. If constructing the mapping infrastructure manually, pass the effective holder to the mapping context before initializing metadata, while ensuring the mapper uses the same conversions configuration. Changing the holder after the context has already created metadata is not a safe way to resynchronize the whole system.

## 8. Choosing a Simple Value or a Structured Object?

This decision should come from how the data is used, not merely from whether the domain class has few fields.

### 8.1. `EmailAddress`: Often Fits a Single-Value Representation

If the system searches emails by the whole address and does not need to store separate parts, a string can be an appropriate representation. The value object still retains type safety benefits in Java.

Clearly specify comparison, normalization, legacy data handling, and indexing. A converter does not automatically create uniqueness rules or indexes in the store.

### 8.2. `Money`: A Value Object May Need Multiple Stored Components

```java
record Money(java.math.BigDecimal amount, String currency) {}
```

If you need to filter by `amount`, sort by numeric value, or check `currency`, combining them into an arbitrary string can make querying and indexing harder. In that case, representing them as structured fields/columns or using store-specific capabilities may be more appropriate.

Marking `Money` as simple does not automatically create two columns and does not solve currency conversion rules.

### 8.3. `Address`: Structured Storage for Component Queries

If you frequently query `address.city`, you need a representation that lets the store and mapper understand that path. Collapsing the entire `Address` into a JSON string and treating it as simple changes how querying works; it does not automatically preserve nested property query semantics.

Some databases support querying JSON or similar structures, but how to declare, query, and index them are store-specific capabilities. `SimpleTypeHolder` does not provide a shared JSON query API across all modules.

| Need | Approach to consider |
| --- | --- |
| Read/write the whole value, whole-value equality | A simple value with explicit conversion |
| Filter, sort, index by components | Structured mapping or store type supporting component queries |
| Reference another aggregate | Module's reference or relationship mechanism, per aggregate design |
| Use driver-specific types | Driver contract and corresponding recognition in the mapper |

## 9. Impact on Repositories and Queries

Suppose the appropriate module's repository declares:

```java
interface CustomerRepository extends Repository<Customer, String> {
    java.util.Optional<Customer> findByEmail(EmailAddress email);
}
```

The example only illustrates the method signature, not a complete repository configuration.

If `email` is stored as a string, query parameters also need to be mapped to the corresponding representation. Many modules apply conversion when mapping parameters, but you must not infer that every query type, projection, or expression goes through the exact same processing path.

During implementation, verify three parts:

1. Writing `new EmailAddress("an@example.test")` produces the right storage representation.
2. Reading that representation restores `EmailAddress`.
3. Querying with the domain value finds the exact saved record.

Store-specific query types, native queries, aggregations, or projections may have different conversion rules. Check the exact path used by the application.

### Sub-Property Paths Are Not Formed Automatically

When `email` is stored as a single string, you cannot assume the path `email.value` exists in the data. A derived query method attempting to traverse into `value` may not be supported or may not match the chosen schema.

Similarly, sorting must target a property or representation that the store can actually sort. Adding `EmailAddress` to the holder does not automatically teach the store how to sort by an arbitrary business rule.

## 10. Common Mistakes and How to Isolate Them

| Symptom | Hypothesis to check | Direction to resolve |
| --- | --- | --- |
| Mapper unexpectedly inspects fields inside value object | Type not properly classified; custom conversions not in use | Inspect active holder and conversions registration point |
| Type is simple but writing data still fails | Missing write path or driver does not accept target type | Check converter, binding, codec, and schema |
| Write works but reading fails | Missing read converter; old data has different representation; constructor rejects data | Compare actual stored data and read path |
| Converter exists but is never called | Registered in wrong infrastructure or processing path does not use it | Identify active mapper/repository and how module picks conversions |
| Store-specific types break after customization | Store's holder/conversions were replaced | Add via extension mechanism and preserve store configuration |
| Query by value object finds no data | Parameter representation differs from stored data, or query uses a different mapping path | Inspect post-mapping query value on the exact query type |
| Multiple domain objects suddenly treated as simple | Registered an overly broad supertype or interface | Narrow the set of custom simple types |

The symptoms above are isolation clues, not definitive diagnoses for every store. Avoid assuming that all conversion bugs are caused by `SimpleTypeHolder`.

### Concise Inspection Sequence

1. Identify the runtime type of the value, the declared type of the property, and the store module processing it.
2. Inspect simple types from the actual configuration, not just from a standalone holder created for testing.
3. Identify the source/target type pair and direction of the registered converter.
4. Compare the written representation against the actual schema or data structure.
5. Check the write path, read path, and required query paths separately.

Calling `SimpleTypeHolder.DEFAULT.isSimpleType(...)` only shows the result of the default holder. It does not prove the active repository configuration uses that holder.

## 11. Verifying the Conversion Contract During Implementation

The example below tests the converter pair directly in a round-trip:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class EmailAddressConversionTest {

    @Test
    void preservesValueAcrossWriteAndRead() {
        EmailAddress original = new EmailAddress("an@example.test");
        EmailAddressWriteConverter writer = new EmailAddressWriteConverter();
        EmailAddressReadConverter reader = new EmailAddressReadConverter();

        String stored = writer.convert(original);
        EmailAddress restored = reader.convert(stored);

        assertEquals("an@example.test", stored);
        assertEquals(original, restored);
    }
}
```

This test confirms that the two converters work together according to the chosen contract. It does not confirm converter registration, mapping context, driver, or repository behavior.

When applying to a specific module, integration tests are more valuable than merely asserting `isSimpleType(...) == true`. An appropriate scenario includes:

- Saving an aggregate containing `EmailAddress` and observing the storage representation.
- Reading the aggregate back and verifying the domain type and value.
- Executing the exact query used by the application with the corresponding domain parameter.
- If a format change occurred, testing data that existed before the change.

The test snippets in this lesson are educational examples, not results run against a specific store.

## 12. Data Representation Changes Need a Compatibility Plan

Suppose `email` was previously stored as an object with a `value` field, and later changed to a string. This is a storage contract change, even though the Java domain class stays the same.

Consider:

- How legacy data is read during the transition period.
- Whether migration, backfill, or temporary multi-representation support is needed.
- Which queries and indexes reference the old path.
- Whether concurrently running application versions can read each other's data.
- Whether a rollback can restore the ability to read newly written data.

Changing only the holder or converter does not transform already persisted data. If the mapper stops inspecting properties because the type is now simple, the new metadata will not automatically alter schemas or update old query paths.

With a broad target type like `String`, a global reading converter could also apply to every domain property with a matching target type. If individual properties require different rules, evaluate property-level conversion mechanisms supported by the module, or split domain types for a clearer contract.

## 13. Comprehension Self-Check

**Question 1. `EmailAddress` is an immutable record, so is it a simple type by default?**

You cannot conclude this from being a record or immutable. Check the effective holder and the module's conversions configuration.

**Question 2. `holder.isSimpleType(EmailAddress.class)` returns `true`; can we conclude the database can store it?**

No. The result only confirms classification in that holder. A conversion path or corresponding support in the mapper/driver, along with a valid storage representation, is still required.

**Question 3. Why not just create a holder that includes `EmailAddress` and stop there?**

Because a holder does not provide value conversion logic. In the case of storing as a string, you need to configure write/read paths and integrate them into the right store infrastructure.

**Question 4. Is having a `String -> EmailAddress` converter enough for both saving and reading?**

Not yet. That converter describes the read direction; it does not automatically generate the reverse conversion. A suitable write path or another configured mechanism is needed.

**Question 5. Why can a structured document type still be treated as simple?**

Because "simple" describes the mapper's processing boundary. The module can hand the whole value over to the store's processing layer without constructing a persistent entity for each internal property.

**Question 6. If `Address` is changed to a string, will derived queries on `address.city` continue working as before?**

There is no such guarantee. You must re-evaluate the representation, metadata, query capabilities, and indexes of the module being used.

## 14. Key Principles to Remember

`SimpleTypeHolder` is a type classification tool in Spring Data Commons' mapping infrastructure. It helps determine the data processing boundary, while value conversion and actual reading/writing belong to other components.

When extending mapping, start with the storage contract: how will the value object be represented, do its components need to be queried, and how is legacy data read? Then configure conversions through the right module's extension point, preserving the types and converters provided by the store.

A successful configuration must simultaneously match three things: **metadata understands the domain type properly, conversion produces the right representation, and the store can read/write that representation**.