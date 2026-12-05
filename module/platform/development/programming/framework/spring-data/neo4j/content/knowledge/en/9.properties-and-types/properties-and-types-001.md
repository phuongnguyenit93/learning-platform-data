# Cypher Types, Java Types, and Default Driver Conversions

This lesson belongs to the **Properties and Types** chapter of the **SPRING_DATA_NEO4J** module. When building a graph data layer with Spring Data Neo4j, data passes through multiple layers: node and relationship properties stored in Neo4j, Cypher queries processing values, the Neo4j Java Driver converting them into Java types, and Spring Data Neo4j mapping them into entities. Understanding these type layers clearly helps prevent precision loss, conversion errors, and unpersistable data models.

The first distinction to make is that **Cypher value types** are broader than **property types that can be stored in the graph**. A query can construct and return maps, nested lists, or `null`, but not all such values can be assigned directly as properties of a node or relationship. The driver also has its own mapping rules: Cypher `INTEGER` is read as Java `Long`, `FLOAT` as `Double`, while temporal and spatial types have specialized Java types.

## 1. Three Data Type Layers

In a Spring Data Neo4j application, the same value can appear across three different layers:

1. **Neo4j/Cypher types:** define the values processed by queries, such as `INTEGER`, `FLOAT`, `STRING`, `LIST`, `MAP`, `DATE`, and `POINT`.
2. **Java Driver types:** define how the driver represents values when sending parameters or reading results, such as `Long`, `Double`, `String`, `List`, `Map`, `LocalDate`, and `Point`.
3. **Entity types:** define the Java properties of the domain model, such as `long`, `String`, `LocalDate`, `List<String>`, or a custom business type converted using a converter.

These layers are related to each other, yet they are not identical. For example, a Java property declared as `int` can still be stored as Cypher `INTEGER`; when read using the Driver, the value is represented by default as `Long`. Spring Data Neo4j can convert that value to an `int` entity field if it falls within the valid range. When reading directly via the Driver, the application must explicitly call the appropriate conversion method.

## 2. Basic Cypher Value Types

Cypher supports the following common type groups:

| Group | Cypher Type | Examples |
|---|---|---|
| Boolean | `BOOLEAN` | `true`, `false` |
| Integer | `INTEGER` | `0`, `42`, `-9000000000` |
| Floating-point | `FLOAT` | `3.14`, `-0.5` |
| String | `STRING` | `'Neo4j'`, `'Spring Data'` |
| List | `LIST` | `[1, 2, 3]`, `['neo4j', 'java']` |
| Map | `MAP` | `{name: 'Lan', active: true}` |
| Temporal | `DATE`, `TIME`, `LOCAL TIME`, `DATETIME`, `LOCAL DATETIME`, `DURATION` | `date('2026-11-26')`, `datetime()` |
| Spatial | `POINT` | `point({longitude: 106.7, latitude: 10.8})` |
| Graph values | `NODE`, `RELATIONSHIP`, `PATH` | nodes, relationships, and paths returned by queries |
| Special value | `NULL` | `null` |

`INTEGER` in Neo4j is a 64-bit signed integer; `FLOAT` is a 64-bit floating-point number. This is an important point when mapping to Java: you should not assume an `INTEGER` value in Driver results is always an `Integer` simply because the data is small.

### Query Values vs. Stored Properties

Cypher can create maps and lists to pass parameters, build results, group data, or perform intermediate processing. However, node and relationship properties only support a specific set of storable data types. Scalar, temporal, spatial types, and compatible lists of them can be stored as properties. Some important limitations include:

- Properties cannot store `null`. Assigning `null` to a property via `SET` means deleting that property.
- Properties cannot store a map as a single value.
- Properties cannot store nested lists or lists containing values outside the supported property types.
- A list stored as a property must have elements of compatible types; heterogeneous lists can be used in Cypher expressions, but not every list can be stored as a property.
- Nodes, relationships, and paths are graph values in queries, not property types to be assigned to another property.

For example, the query below is valid because the map is used as a parameter and its fields are assigned individually as properties:

```cypher
WITH {name: 'Lan', age: 28, active: true} AS input
CREATE (c:Customer)
SET c.name = input.name,
    c.age = input.age,
    c.active = input.active
RETURN c;
```

Meanwhile, you cannot use `SET c.profile = input` to store the entire `input` map as a single property. If you need to store nested structures, consider splitting them into flat properties, modeling them as related nodes, or serializing them into a string following a clearly versioned format.

## 3. Default Conversions of the Neo4j Java Driver

When reading results, the Java Driver provides `Value` to access each value in a `Record`. The `asObject()` method converts the value to its default Java type. The following table summarizes common mappings:

| Cypher Type | Default Java Type When Read |
|---|---|
| `BOOLEAN` | `Boolean` |
| `INTEGER` | `Long` |
| `FLOAT` | `Double` |
| `STRING` | `String` |
| `LIST` | `List<Object>` |
| `MAP` | `Map<String, Object>` |
| `NODE` | `org.neo4j.driver.types.Node` |
| `RELATIONSHIP` | `org.neo4j.driver.types.Relationship` |
| `PATH` | `org.neo4j.driver.types.Path` |
| `DATE` | `java.time.LocalDate` |
| `TIME` | `java.time.OffsetTime` |
| `LOCAL TIME` | `java.time.LocalTime` |
| `DATETIME` | `java.time.ZonedDateTime` |
| `LOCAL DATETIME` | `java.time.LocalDateTime` |
| `DURATION` | `org.neo4j.driver.types.IsoDuration` |
| `POINT` | `org.neo4j.driver.types.Point` |
| `NULL` | `null` |

The types in the table represent how the Driver represents values when read directly. Spring Data Neo4j adds a mapping and conversion layer to convert results into entity properties. You should not confuse the Driver's conversion table with required field types in an entity.

### INTEGER Is Always Read as Long

Example query:

```cypher
RETURN 42 AS quantity;
```

When reading with the Driver:

```java
Record record = result.single();
long quantity = record.get("quantity").asLong();
```

`asLong()` is the natural choice for `INTEGER`. If you need `int`, you can call `asInt()` when you are sure the value falls within the Java `int` range. If the value exceeds the range, the conversion will fail. For quantities, counters, or numeric IDs, choose the Java type based on the actual domain range.

### FLOAT Is Read as Double

Cypher `FLOAT` corresponds to Java `Double`. Example:

```cypher
RETURN 19.75 AS unitPrice;
```

```java
double unitPrice = record.get("unitPrice").asDouble();
```

You should not use binary floating-point numbers to store monetary amounts that require exact decimal precision. Floating-point arithmetic can introduce rounding errors. For currency, amounts are typically stored as integers in the smallest currency unit (such as cents) along with a currency code; or a converter is used to represent a monetary type as a string/value with a clear convention.

Cypher does not have a dedicated decimal property type equivalent to `BigDecimal`. If the domain uses `BigDecimal`, define scale and rounding rules and convert it to an integer in the smallest unit or a formatted string with a clear convention. Do not arbitrarily convert to `double` if decimal precision must be preserved.

### LIST and MAP

The Driver returns lists as `List<Object>` and maps as `Map<String, Object>`. You can read specific element types using conversion methods:

```cypher
RETURN ['neo4j', 'spring', 'java'] AS tags,
       {name: 'Lan', age: 28} AS profile;
```

```java
List<String> tags = record.get("tags")
    .asList(Value::asString);

Map<String, Object> profile = record.get("profile").asMap();
```

Maps and lists are very useful for intermediate data or aggregated results. Being able to read them via the Driver does not mean that the entire structure can be stored as a single property on a node.

## 4. Reading Results with Value and Record

A `Record` contains the columns returned by a query. Each column is accessed by name or position and returns a `Value`. Use strongly typed conversion methods to avoid unsafe casting:

```java
import java.time.LocalDate;
import java.util.List;

import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

Record record = result.single();

String name = record.get("name").asString();
long age = record.get("age").asLong();
LocalDate birthday = record.get("birthday").asLocalDate();
List<String> tags = record.get("tags").asList(Value::asString);
```

Column names must match the aliases in `RETURN`. For example, `RETURN c.name AS name` produces the `name` column; if the query changes the alias to `customerName`, the reading code must change accordingly.

When the data type is uncertain, inspect `Value` before converting:

```java
Value nicknameValue = record.get("nickname");

String nickname = nicknameValue.isNull()
    ? null
    : nicknameValue.asString();
```

Do not call `asString()`, `asLong()`, or other conversion methods before verifying whether the value can be null and has a compatible type. If the query returns a node or relationship, use `asNode()` or `asRelationship()` instead of trying to read it like a regular property map.

## 5. Passing Java Parameters to Cypher

The Driver also converts Java values into Cypher parameters. Common types such as `String`, `Boolean`, `Long`, `Double`, `Map`, `Iterable`, supported `java.time` types, `IsoDuration`, and `Point` can be bound directly.

Example creating a customer with a birthday and a list of tags:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;

Map<String, Object> parameters = Map.of(
    "name", "Lan",
    "age", 28L,
    "birthday", LocalDate.of(1998, 4, 12),
    "tags", List.of("neo4j", "java")
);

session.run("""
    CREATE (c:Customer {
        name: $name,
        age: $age,
        birthday: $birthday,
        tags: $tags
    })
    """, parameters);
```

Parameters separate data from the Cypher query string and allow the Driver to handle data types. Do not concatenate input strings into query statements. Map parameters may contain nested maps or lists for query processing; however, if a value is ultimately assigned to a property, that value must still belong to the property types supported by Neo4j.

Nodes, relationships, and paths returned from one query are not parameter types to be sent back into another query. When you need to reference a node in a subsequent query, use an application-managed ID property or a unique business key to look up the node again. Avoid relying on internal IDs for persistent references.

## 6. Temporal Types and Semantic Selection

Neo4j supports several temporal types. Choose the type based on business semantics, especially whether the point in time is associated with a time zone.

| Cypher Type | Java Driver Type | Common Meaning |
|---|---|---|
| `DATE` | `LocalDate` | Calendar date, without time or time zone |
| `LOCAL TIME` | `LocalTime` | Time of day, without date or time zone |
| `TIME` | `OffsetTime` | Time of day with UTC offset |
| `LOCAL DATETIME` | `LocalDateTime` | Local date and time, without time zone |
| `DATETIME` | `ZonedDateTime` | Instant with time zone/offset information |
| `DURATION` | `IsoDuration` | Duration in months, days, and time components |

Example:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalDate birthday = LocalDate.of(1998, 4, 12);
LocalDateTime localAppointment = LocalDateTime.of(2026, 11, 26, 9, 30);
ZonedDateTime createdAt = ZonedDateTime.now(ZoneId.of("Asia/Ho_Chi_Minh"));
```

`LocalDateTime` does not contain a time zone, so it cannot determine an absolute point in time on its own without context. For system-wide timestamps such as order creation or event reception, use a type with an offset/time zone or a consistent UTC convention. For birthdays, calendar expiration dates, or holidays, `DATE` is usually more appropriate.

`DURATION` in Cypher can represent months, days, and sub-second durations. The Driver uses `IsoDuration` to preserve these components. `java.time.Duration` only represents durations in seconds and nanoseconds and cannot represent the concept of calendar months; therefore, you should not automatically replace `IsoDuration` with `Duration` if the data includes a month component.

## 7. Spatial Type POINT

Neo4j supports `POINT` for geographic and Cartesian coordinates. The Driver represents this value with `org.neo4j.driver.types.Point`. In Cypher, you can create a geographic point as follows:

```cypher
CREATE (office:Office {
    location: point({longitude: 106.7009, latitude: 10.7769})
})
RETURN office.location AS location;
```

WGS-84 geographic points use SRID `4326`; coordinates are passed in longitude-then-latitude order in a map using `longitude` and `latitude`. For Cartesian coordinates, axis semantics and coordinate reference systems must be clearly defined by the business domain.

When reading `POINT` with the Driver:

```java
import org.neo4j.driver.types.Point;

Point location = record.get("location").asPoint();
double longitude = location.x();
double latitude = location.y();
```

Check the coordinate system/SRID before interpreting `x()` and `y()` as longitude and latitude. Not every `POINT` is a WGS-84 geographic coordinate.

## 8. Null and Property Absence

In Cypher, `null` represents an unknown or missing value. For node and relationship properties, no null values are stored. The following statement removes the `nickname` property from the node:

```cypher
MATCH (c:Customer {id: $id})
SET c.nickname = null;
```

Afterward, the expression `c.nickname` returns `null`. You can check for it using `IS NULL` or `IS NOT NULL`:

```cypher
MATCH (c:Customer)
WHERE c.nickname IS NULL
RETURN c;
```

Do not use the `= null` comparison to check for missing values. In Cypher's three-valued logic, an expression like `c.nickname = null` evaluates to `null`, not `true`. Using `IS NULL` expresses the intended check properly.

When reading results with the Java Driver, a null value is represented as `null` when calling `asObject()`, or checked via `Value.isNull()`. In an entity, reference properties can receive `null` if the property does not exist; primitive types like `int` or `boolean` cannot represent null. If you need to distinguish "no data" from the default value `0` or `false`, use wrapper types (`Integer`, `Boolean`) or an appropriate reference type.

## 9. Mapping Types to Spring Data Neo4j Entities

Spring Data Neo4j uses entity metadata to map properties. Common Java types such as `String`, `Long`, `Double`, `Boolean`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, and compatible collections are supported through default conversions.

Entity example:

```java
import java.time.LocalDate;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Property;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    @Property("full_name")
    private String name;

    private Long age;

    private LocalDate birthday;

    private List<String> tags;
}
```

`@Property("full_name")` maps the `name` field to the `full_name` property in Neo4j. The Java type must be compatible with a value storable in a property. If you need a map or nested structure, design the storage approach explicitly instead of assuming Spring Data Neo4j can persist every Java type directly.

### Custom Domain Types and Custom Converters

When a domain model has custom types such as `Money`, `AddressCode`, or `EmailAddress`, you can register reading and writing converters to translate that type into a Neo4j-supported property type. For example, storing `Money` as a string formatted as `CURRENCY:minorUnits`:

```java
public record Money(String currency, long minorUnits) {
}
```

Writing converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class MoneyWriteConverter implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.currency() + ":" + source.minorUnits();
    }
}
```

Reading converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class MoneyReadConverter implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        String[] parts = source.split(":", 2);
        return new Money(parts[0], Long.parseLong(parts[1]));
    }
}
```

Register the converters in `Neo4jConversions`:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.convert.Neo4jConversions;

@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        return new Neo4jConversions(List.of(
            new MoneyWriteConverter(),
            new MoneyReadConverter()
        ));
    }
}
```

A writing converter must convert to a type that Neo4j can store as a property; a reading converter must restore the domain type. For monetary data, this example keeps the amount as an integer in minor units inside a string and avoids floating-point errors. In a production system, validate currency codes, string formats, and handle legacy data before changing conventions.

## 10. Common Conversion Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Casting `INTEGER` to `Integer` fails | The Driver represents it as `Long` by default, or the value exceeds `int` bounds | Use `Long`/`long`; only use `asInt()` when bounds are guaranteed |
| Monetary values have rounding errors | Using `FLOAT`/`Double` for decimal calculations | Store minor units as integers or use a converter with a clear convention |
| Storing a map as a property fails | Map is not a Neo4j property type | Split the map into properties, related nodes, or serialize to a string |
| Storing a nested list fails | List structure is outside the supported property set | Flatten the data or model it as nodes |
| Reading a string from a null value throws an error | Calling `asString()` before checking for null | Check `isNull()` and handle the missing case |
| Timestamps have timezone offsets wrong | Using `LocalDateTime` for an absolute instant | Use `ZonedDateTime`/offset types or a UTC convention |
| Cannot convert custom domain type | Corresponding reading/writing converter is not registered | Register converters in `Neo4jConversions` |

## 11. Data Type Design Principles

- Choose Cypher types according to data semantics and choose corresponding Java types, not merely because sample values are currently small.
- Remember that `INTEGER` is read by the Driver as `Long` and `FLOAT` as `Double`.
- Distinguish Cypher values usable inside queries from property types storable on nodes or relationships.
- Use temporal types with or without time zones according to business semantics.
- Use `IsoDuration` when you need to preserve all components of Cypher `DURATION`.
- Do not use `Double` for monetary amounts requiring decimal precision.
- Check for null before calling conversion methods on `Value`.
- Use custom converters for custom domain types and ensure the final stored type belongs to the property types supported by Neo4j.
- Use Cypher parameters instead of string concatenation to pass data from Java.

When data flows from Cypher through the Java Driver and into entities, each layer has its own type rules. Understanding default conversions and Neo4j property limitations makes the data model clear, reduces runtime errors, and preserves data meaning across the entire persistence layer.
