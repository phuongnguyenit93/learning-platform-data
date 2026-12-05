# Mapping Value Objects and Multi-Property Data via the Composite Mechanism

In an object-oriented model, a value object often groups related values into a single business-meaningful type. For example, `Address` consists of street, city, and postal code; `Price` consists of amount and currency. In Neo4j, properties of a node or relationship must be data types supported by the database. An arbitrary Java object does not automatically become a nested property on a node.

Spring Data Neo4j (SDN) provides `@CompositeProperty` to map a map-like value into multiple properties on the same node or relationship. If the domain model wants to keep a value object like `Address`, you can write a `Neo4jPersistentPropertyToMapConverter` to decompose the object into a map when writing and reassemble the object when reading. This way, Java still represents a unified concept, while Neo4j stores each component as an independent property queryable with Cypher.

## 1. What Problem Does a Composite Property Solve?

Suppose a `Person` has a contact address. In Java, the address is a value object:

```java
public record Address(
    String street,
    String city,
    String postalCode
) {
}
```

We want business code to use `person.getAddress().city()` instead of managing three separate fields `addressStreet`, `addressCity`, `addressPostalCode`. However, a Neo4j node does not have a nested object structure like a JSON document. Node properties are flat.

Composite mapping decomposes the address into separate properties on the node:

```text
(:Person {
    name: "An",
    address_street: "12 Nguyen Hue",
    address_city: "Ho Chi Minh City",
    address_postalCode: "700000"
})
```

When SDN reads the node, the converter collects properties sharing the same prefix into an `Address`. When writing the node, the converter decomposes `Address` into corresponding keys/values.

A composite property has the following characteristics:

- Components are stored directly on the node or relationship containing the annotated field.
- Component properties share a common prefix so SDN recognizes they belong to the same Java field.
- No new node is created and no new relationship is created.
- Components remain independent Neo4j properties that can be filtered, sorted, or indexed individually.
- `@CompositeProperty` has been supported since Spring Data Neo4j 6.0.

## 2. Distinguishing Composite Value Objects from Relationships

Not every Java object with multiple fields should be mapped as a composite. Choose the structure based on the meaning of the data:

| Characteristic | Composite Property | Node and Relationship |
|---|---|---|
| Nature | Value belonging to the parent node/relationship | Entity with its own identity |
| Storage | Multiple flat properties on the same node/relationship | Separate node and connecting edge in the graph |
| Lifecycle | Usually depends on the containing object | Can be referenced from multiple nodes and managed independently |
| Querying | Direct filtering by component properties | Traversal through relationships and filtering related nodes |
| Examples | Shipping address, date range, monetary info | Customer, order, product, organization |

`Address` is usually a composite if it merely describes a `Person`'s address and does not require its own identity. If an address is shared by multiple people, has its own change history, or requires relationships pointing to the address, consider modeling `Address` as a node.

## 3. Using @CompositeProperty Directly with Map

SDN provides built-in composite mapping for `Map<String, Object>` and `Map` with enum keys. Each entry in the map becomes a property on the node or relationship containing that field.

Example of an entity with a flexible metadata group:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.CompositeProperty;

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String name;

    @CompositeProperty(prefix = "metadata", delimiter = "_")
    private Map<String, Object> metadata = new LinkedHashMap<>();

    protected Person() {
    }

    public Person(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public String getCode() {
        return code;
    }

    public Map<String, Object> getMetadata() {
        return metadata;
    }
}
```

When `metadata` contains the entries `source`, `externalId`, and `syncVersion`, the node might contain:

```text
(:Person {
    name: "An",
    metadata_source: "crm",
    metadata_externalId: "C-100",
    metadata_syncVersion: 4
})
```

The prefix `metadata` and delimiter `_` produce property names in the form `metadata_key`. If `prefix` is omitted, SDN uses the Java field name as the prefix. If `delimiter` is omitted, the default delimiter is a dot (`.`). Both values can be customized for compatibility with an existing Neo4j schema.

Map keys must be `String` or an enum. Values must be types Neo4j/SDN can convert into valid properties, or have a matching converter registered. Default composite mapping does not support nested maps.

## 4. Querying Composite Components with Cypher

Composite mapping does not hide component properties from the Neo4j schema. They remain flat properties and can be queried directly:

```cypher
MATCH (p:Person)
WHERE p.metadata_source = $source
RETURN p.name AS name,
       p.metadata_externalId AS externalId,
       p.metadata_syncVersion AS syncVersion;
```

You can update a single entry with Cypher:

```cypher
MATCH (p:Person {code: $personCode})
SET p.metadata_syncVersion = $version
RETURN p;
```

When SDN subsequently reads the node, the `syncVersion` entry is collected back into the `metadata` map. If the application writes data directly with Cypher, property names must follow the exact same prefix and delimiter rules that the entity uses.

If you frequently filter by a dynamic key, consider creating an index on the actual queried property. You cannot create a single shared index for all dynamic keys if each key is stored as a different Neo4j property.

## 5. Using Enum Keys and Normalizing Key Names

SDN also supports maps with enum keys:

```java
public enum IntegrationField {
    SOURCE,
    EXTERNAL_ID,
    SYNC_VERSION
}
```

```java
@CompositeProperty(prefix = "integration", delimiter = "_")
private Map<IntegrationField, Object> integration = new LinkedHashMap<>();
```

Enum keys are converted into property names using `@CompositeProperty`'s key transformation mechanism. The annotation has a `transformKeysWith` attribute to configure key transformation during the read and write phases. If you need key names following a different convention, use a deterministic, stable, and reversible transformation; avoid relying on display names that may vary by locale.

When renaming an enum constant or changing the transformation rule, existing properties in Neo4j are not automatically renamed. A data migration plan is needed to prevent SDN from failing to collect old keys back into the map.

## 6. Mapping a Value Object with a Custom Converter

The default map support works well for flexible metadata. For a value object with a fixed structure such as `Address`, you can provide a custom converter for `@CompositeProperty`.

First, declare the value object:

```java
public record Address(
    String street,
    String city,
    String postalCode
) {
}
```

The converter must implement both directions:

- `decompose`: transforms `Address` into `Map<String, Value>` to write the component properties.
- `compose`: receives a map of `Value` objects from the Neo4j Driver and reconstructs `Address`.

Example:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.neo4j.driver.Value;
import org.springframework.data.neo4j.core.convert.Neo4jConversionService;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyToMapConverter;
import org.springframework.data.util.TypeInformation;

public final class AddressToMapConverter
        implements Neo4jPersistentPropertyToMapConverter<String, Address> {

    @Override
    public Map<String, Value> decompose(
            Address address,
            Neo4jConversionService conversionService) {

        Map<String, Value> values = new LinkedHashMap<>();

        if (address == null) {
            return values;
        }

        values.put("street", conversionService.writeValue(
            address.street(), TypeInformation.of(String.class), null));
        values.put("city", conversionService.writeValue(
            address.city(), TypeInformation.of(String.class), null));
        values.put("postalCode", conversionService.writeValue(
            address.postalCode(), TypeInformation.of(String.class), null));

        return values;
    }

    @Override
    public Address compose(
            Map<String, Value> source,
            Neo4jConversionService conversionService) {

        String street = (String) conversionService.readValue(
            source.get("street"), TypeInformation.of(String.class), null);
        String city = (String) conversionService.readValue(
            source.get("city"), TypeInformation.of(String.class), null);
        String postalCode = (String) conversionService.readValue(
            source.get("postalCode"), TypeInformation.of(String.class), null);

        return new Address(street, city, postalCode);
    }
}
```

`Neo4jConversionService` is passed into the converter to delegate converting values to Neo4j Driver `Value` types and back. This way, the converter does not need to handle every scalar type manually and can leverage conversions already registered in SDN.

Attach the converter to the field:

```java
import org.springframework.data.neo4j.core.schema.CompositeProperty;

@CompositeProperty(
    prefix = "address",
    delimiter = "_",
    converter = AddressToMapConverter.class
)
private Address address;
```

When writing, `Address` is decomposed into the properties `address_street`, `address_city`, and `address_postalCode`. When reading, SDN collects properties matching the prefix, invokes `compose`, and assigns an `Address` object to the field.

The converter should explicitly handle missing keys or null values. The example above allows `compose` to accept missing keys and produce `null` fields; if an address strictly requires all three components, validate and raise an invalid data error instead of silently creating an incomplete object. How `address == null` is handled in `decompose` should also be tested against the application's update policy, especially when previously saved composite properties need to be removed.

## 7. Reusable Custom Converters

If the same value object appears in multiple entities, the converter can be reused via bean reference. `@CompositeProperty` provides both `converter` to specify a class and `converterRef` to reference a Spring bean implementing `Neo4jPersistentPropertyToMapConverter`.

Example bean declaration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jMappingConfiguration {

    @Bean
    AddressToMapConverter addressToMapConverter() {
        return new AddressToMapConverter();
    }
}
```

Then use the bean reference:

```java
@CompositeProperty(
    prefix = "billingAddress",
    delimiter = "_",
    converterRef = "addressToMapConverter"
)
private Address billingAddress;
```

Use `converterRef` when the converter needs Spring-managed dependencies or shared configuration. If the converter has no dependencies and can be instantiated directly, the `converter` attribute is usually simpler.

## 8. Composite Properties on Relationship Properties

Composite mapping is not limited to nodes. It can also be declared on fields inside a `@RelationshipProperties` class.

For example, a `MEMBER_OF` relationship with additional classification information provided by an external system:

```java
import java.util.Map;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;
import org.springframework.data.neo4j.core.schema.CompositeProperty;

@RelationshipProperties
public class Membership {
    @RelationshipId
    private Long id;

    private String role;

    @CompositeProperty(prefix = "external", delimiter = "_")
    private Map<String, Object> externalMetadata;

    @TargetNode
    private Team team;
}
```

Entries of `externalMetadata` become properties of the relationship, such as `external_source` or `external_reference`. They do not become properties of the `Person` or `Team` node.

When querying with Cypher, access the properties on the relationship:

```cypher
MATCH (p:Person)-[r:MEMBER_OF]->(t:Team)
WHERE r.external_source = $source
RETURN p.name, t.name, r.external_reference;
```

This is useful when data belongs to the relationship itself, such as sync source, reference code, or group membership metadata.

## 9. CompositeProperty, ConvertWith, and Neo4jConversions

SDN offers multiple conversion extension points. Choose the right API based on the shape of the data to be stored:

| Mechanism | Data Shape in Neo4j | Scope |
|---|---|---|
| Default `@CompositeProperty` | A map decomposed into multiple flat properties | A specific field on a node/relationship |
| `@CompositeProperty` with `Neo4jPersistentPropertyToMapConverter` | A value object decomposed into multiple flat properties | A specific field on a node/relationship |
| `@ConvertWith` with `Neo4jPersistentPropertyConverter` | A field converted into a single Driver `Value` | A specific field |
| `Neo4jConversions` with `GenericConverter` | Java type globally converted to/from Driver `Value` | Properties or query parameters using that type |

### @ConvertWith for a Single Property

If `Money` is stored as a single string value such as `"125.50 USD"`, a single-property converter is more suitable than composite mapping. `Neo4jPersistentPropertyConverter<Money>` defines `write(Money)` returning a `Value` and `read(Value)` reconstructing `Money`.

### Neo4jConversions for Shared Types

If you want a converter to apply to a Java type across multiple entities or as parameters to `@Query`, you can implement `GenericConverter` and register it in a `Neo4jConversions` bean:

```java
import java.util.Collections;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.GenericConverter;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        Set<GenericConverter> converters =
            Collections.singleton(new MoneyValueConverter());
        return new Neo4jConversions(converters);
    }
}
```

The example only illustrates registration. `MoneyValueConverter` must declare the appropriate conversion pairs between `Money` and `org.neo4j.driver.Value`, and handle both read and write directions if used for entity properties. If only used as an input parameter for custom queries, a one-way converter from `Money` to `Value` is sufficient.

Do not register a type as both a scalar `Value` and a composite map for the same field. The two mechanisms have different storage shapes; choose one clear mechanism per property.

## 10. Limitations and Design Rules

When using composite mapping, keep in mind:

1. Map keys only support `String` or enums; do not use arbitrary objects as property names.
2. Nested maps are not supported by default composite mapping. If a value object has a nested structure, a custom converter must flatten the structure into top-level keys.
3. Each component property must be convertible into a valid Neo4j property type. Use `Neo4jConversionService` to leverage registered conversions.
4. Prefix and delimiter must remain stable. Changing them can prevent SDN from matching previously written properties when reading.
5. Avoid key name collisions with other properties on the same node or relationship. For example, `address_city` should not simultaneously exist as another independent field.
6. Name keys cleanly for Cypher queries and schema conventions. If keys contain special characters, queries may require proper property access syntax.
7. `null` values are not stored as null-valued Neo4j properties; setting null removes the property. Clarify missing keys versus key deletion in your business logic.
8. Composite properties do not replace nodes/relationships if components need independent identity, lifecycle, or graph links.
9. When using a custom converter, test both `decompose` and `compose` directions, including missing keys, nulls, and data written outside SDN.

## 11. Verifying Composite Data

After saving a `Person` with an `Address`, verify the flat properties:

```cypher
MATCH (p:Person {name: $name})
RETURN p.address_street AS street,
       p.address_city AS city,
       p.address_postalCode AS postalCode;
```

Check the prefixed keys:

```cypher
MATCH (p:Person)
RETURN keys(p) AS propertyKeys;
```

When testing the converter, test at least:

- Writing a complete value object and reading it back into an object with equal values.
- Writing a value object with an optional field set to null.
- Updating one component and verifying the remaining components are preserved properly.
- Deleting or setting the value object to null according to the chosen policy.
- Reading a node created directly with Cypher where one or more composite properties are missing.
- Checking that property prefixes do not conflict with independent fields on the entity.

A round-trip test should compare by value of the value object rather than Java object identity, since the converter may create a new instance when reading.

## 12. Common Mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| SDN does not map a nested POJO as a property | Neo4j does not store arbitrary objects as nested objects | Use `@CompositeProperty` with a to-map converter or model as nodes/relationships |
| `@CompositeProperty` does not accept `Address` | Default converter only handles maps | Provide a `Neo4jPersistentPropertyToMapConverter` |
| Map field is not read completely | Prefix or delimiter does not match property names in the graph | Check `prefix`, `delimiter`, and written keys |
| Converter fails when reading missing properties | `compose` assumes every key always exists | Handle null/missing keys or validate data |
| Old data is no longer collected into the composite | Changed prefix, delimiter, or key transformation without migration | Keep naming conventions stable or migrate old properties |
| Cannot query nested map | Default composite mapping does not support nested maps | Flatten the map using a custom converter |
| Relationship property appears in the wrong place | Composite field placed on the wrong node or confused with `@RelationshipProperties` | Determine whether the data belongs to the node or the edge and place the field accordingly |
| Custom converter is not used | Missing `converter`/`converterRef` or `Neo4jConversions` registered in the wrong scope | Check annotations and bean configuration |

## 13. Process for Choosing a Mapping Mechanism

1. Determine whether the data is a value object or an entity with its own identity.
2. If it is a single value representable by a Neo4j type, use default conversion or a single-`Value` custom converter.
3. If the data consists of multiple components needing individual querying on the same node/relationship, choose composite mapping.
4. If the structure is a flexible map, use default `@CompositeProperty`.
5. If the structure is a fixed POJO/record, write a `Neo4jPersistentPropertyToMapConverter` and attach it via `@CompositeProperty`.
6. Choose a stable prefix, delimiter, and key naming convention.
7. Test the converter in both directions, including nulls, missing keys, and data written via Cypher.
8. If multiple entities share the same custom scalar type, consider `Neo4jConversions`.
9. If the value object needs its own identity, relationships, or lifecycle, model it as a node and relationship.

## 14. Self-Check

1. Why is a Java value object not automatically stored as a nested object in Neo4j?
2. Which map types does `@CompositeProperty` support by default?
3. How do prefix and delimiter affect the property names written to the graph?
4. When do you need to implement `Neo4jPersistentPropertyToMapConverter`?
5. What are the two methods `decompose` and `compose` responsible for?
6. Why are nested maps not supported by default composite mapping?
7. What is the difference between `@CompositeProperty` and `@ConvertWith`?
8. When should you register a `GenericConverter` in `Neo4jConversions`?
9. If metadata belongs to a relationship rather than a node, where should the composite field be placed?
10. When should a value object be promoted into a separate node?

## References

- [Spring Data Neo4j — Conversions and Composite properties](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j — Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — CompositeProperty API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/schema/CompositeProperty.html)
- [Spring Data Neo4j — Neo4jPersistentPropertyToMapConverter API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyToMapConverter.html)
- [Spring Data Neo4j — Neo4jConversionService API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jConversionService.html)
