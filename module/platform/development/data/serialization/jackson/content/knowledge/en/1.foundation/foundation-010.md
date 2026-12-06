# Core Terminology and Recommended Learning Sequence for Jackson

This lesson lays the foundation for reading, writing, and configuring JSON with Jackson in Java. The goal is to understand which parts make up Jackson, which problem each API solves, which steps data passes through, and in what order to learn so you do not confuse JSON syntax, Java models, and conversion configuration.

The examples use Jackson 2.x APIs in the `com.fasterxml.jackson` package. Use the version managed by your project or Spring Boot; do not mix different Jackson versions in the same application.

## 1. What Is Jackson?

**Jackson** is a data-processing library suite for Java. In web applications, the most frequently used capability is converting between JSON and Java objects:

- **Serialization**: converting Java data into JSON, often called *serializing* or *writing JSON*.
- **Deserialization**: reading JSON and creating corresponding Java data, often called *deserializing* or *reading JSON*.
- **Data binding**: the mechanism that maps JSON structures to Java properties and vice versa.

For example, a Java object:

```java
public record UserDto(long id, String displayName) {}
```

can be written as JSON:

```json
{
  "id": 42,
  "displayName": "An"
}
```

When reading JSON with a matching structure, Jackson instantiates a `UserDto`. Jackson handles parsing syntax, locating properties, converting data types, and invoking appropriate object instantiation. It does not decide the business meaning of the data. Validating whether an email is valid, whether a user is authorized to perform an action, or whether an order is allowed to change state remains the application's responsibility.

JSON is a data format independent of Java. Jackson is one implementation for reading and writing that format in the Java ecosystem.

## 2. Three Core Library Layers

Jackson is commonly understood through three layers with distinct responsibilities:

| Component | Responsibility | Typical API |
| --- | --- | --- |
| **jackson-core** | Reads and writes JSON at the token level, following data streams | `JsonFactory`, `JsonParser`, `JsonGenerator` |
| **jackson-annotations** | Declares mapping rules directly on Java types or properties | `@JsonProperty`, `@JsonIgnore`, `@JsonCreator` |
| **jackson-databind** | Maps between JSON and Java objects; provides the tree model | `ObjectMapper`, `ObjectReader`, `ObjectWriter`, `JsonNode` |

These three layers complement one another:

- `jackson-core` knows how to parse or emit JSON constructs, such as starting an object, reading a field name, or reading a string value.
- `jackson-annotations` provides metadata describing JSON names, properties to ignore, object creation rules, and other settings.
- `jackson-databind` combines parsers/generators with metadata to automatically map data into Java types.

When starting out, begin with `ObjectMapper` in databind. Once you understand data binding, learn the tree model and streaming API to know when lower-level data control is needed.

Jackson also has extension **modules** supporting specific data types or conventions, such as modules for Java dates/times, `Optional` types, or third-party library types. Modules typically register corresponding serializers, deserializers, or extension components.

## 3. Essential Vocabulary

### 3.1. JSON object, array, property, and value

- **JSON object**: a structure enclosed in curly braces `{}`, consisting of name-value pairs.
- **JSON array**: a structure enclosed in square brackets `[]`, containing an ordered sequence of values.
- **Property/field in JSON**: a name attached to a value inside an object, e.g., `"displayName"`.
- **Value**: can be string, number, boolean, `null`, object, or array.
- **Nested object/array**: an object or array located inside another structure.

Example:

```json
{
  "id": 42,
  "active": true,
  "roles": ["READER", "EDITOR"],
  "address": {
    "city": "Da Nang",
    "postalCode": "550000"
  },
  "nickname": null
}
```

A JSON object does not have to correspond to a single class. It can be mapped into a DTO, a `Map`, a `JsonNode`, or read token by token.

### 3.2. POJO, DTO, and Java property

- **POJO (Plain Old Java Object)**: a common term for an ordinary Java object not tied to a special framework.
- **DTO (Data Transfer Object)**: a data type used to carry data across a boundary, such as HTTP requests/responses or between application layers.
- **Java property**: a property recognized by Jackson on a Java type. Depending on configuration and class type, a property may be discovered via getters, setters, fields, constructor parameters, or record components.
- **Constructor-based creation**: how Jackson instantiates an object via a recognized constructor or factory method, instead of creating an empty object and assigning each property.

Do not equate a Java property strictly with a field declared in source code. Jackson can treat a getter and field sharing the same name as parts of a single logical property.

DTOs are generally a good choice for API data because JSON shapes can evolve independently of internal domain models. Do not default to serializing entire domain entities merely because Jackson can do it.

### 3.3. Data binding and JSON processing models

There are three common ways of working:

1. **POJO/data binding model**: maps JSON into classes, records, collections, or maps. Use when the data structure is known.
2. **Tree model**: represents JSON as a traversable, editable tree of nodes. Use when structures vary or only a few branches are needed.
3. **Streaming model**: processes tokens sequentially from an input stream or writes tokens to an output stream. Use when fine-grained control or large-data handling is needed.

The three models are not mutually exclusive. An application can read part of the data via streaming, convert a sub-object to the tree model, and then bind that object into a DTO.

### 3.4. ObjectMapper, ObjectReader, and ObjectWriter

- **`ObjectMapper`** is the primary entry point of databind. It provides read, write, and mapping configuration operations.
- **`ObjectReader`** represents a preconfigured reader, e.g., configured for a specific target type or specific options.
- **`ObjectWriter`** represents a preconfigured writer, e.g., configured for a specific type or pretty printing enabled.
- **`JsonFactory`** creates parsers and generators for the streaming API.

Configure `ObjectMapper` before use and reuse it across the application. `ObjectMapper` is thread-safe for concurrent use once configuration is finished, but avoid mutating mapper configuration while threads are actively using it. When per-operation configuration variants are needed, prefer creating an `ObjectReader` or `ObjectWriter` from the mapper.

### 3.5. JsonNode and the tree model

**`JsonNode`** is the base node type in the tree model. Common node types include:

- `ObjectNode`: JSON object, holding named properties.
- `ArrayNode`: JSON array, holding indexed elements.
- Value nodes: text, number, boolean, null.
- `MissingNode`: result representing a path where no node was found in certain access operations.

The tree model is useful when JSON has optional fields, unstable structures, or the program only needs to read part of a document. It also allows modifying the tree before writing JSON back out.

### 3.6. TypeReference and JavaType

Java uses **type erasure** for generics at runtime. Consequently, passing only `List.class` does not tell Jackson whether the list elements are `UserDto` or another type.

**`TypeReference<T>`** and **`JavaType`** supply full type information for generic structures such as:

- `List<UserDto>`
- `Map<String, UserDto>`
- `Map<String, List<UserDto>>`

This concept must be learned before reading JSON into collections or nested structures with generics.

### 3.7. Serializer, deserializer, and module

- **Serializer** converts a Java value into a JSON structure.
- **Deserializer** converts JSON tokens/structures into a Java value.
- **Custom serializer/deserializer** is an application-provided implementation when default rules cannot satisfy a required format.
- **Jackson module** packages serializers, deserializers, annotation introspectors, or extension components for registration with a mapper.

Write custom serializers/deserializers only after confirming that default mapping and annotations cannot satisfy the requirement. Custom conversion logic increases testing and maintenance responsibility.

### 3.8. Field names, null, missing fields, and default values

The following cases have distinct meanings:

```json
{}
```

```json
{ "nickname": null }
```

```json
{ "nickname": "" }
```

The first case is an absent property; the second has the property with a null value; the third has the property with an empty string. The application must decide how to handle each case. In particular, primitive types such as `int` cannot hold null, so missing or null values may produce default values or errors depending on configuration and context.

A **naming strategy** governs how Java property names map to JSON names, e.g., from `displayName` to `display_name`. An **inclusion rule** governs which properties are written to JSON, such as whether to omit null values.

### 3.9. Polymorphic types and type metadata

**Polymorphic deserialization** reads JSON into one of several subtypes based on type-discrimination metadata. JSON might include a field like `"type": "card"` to indicate which subtype to instantiate.

Type metadata must follow clear conventions and an allowed-types list. Never arbitrarily enable default typing when reading untrusted JSON, because allowing external input to dictate which Java types get instantiated can create security vulnerabilities.

## 4. Mapping Common Java Types

### 4.1. Simple types and nested objects

Strings, booleans, numbers, and enums usually map directly. Nested objects typically map into another DTO.

```java
public record AddressDto(String city, String postalCode) {}

public record UserDto(
    long id,
    String displayName,
    boolean active,
    AddressDto address
) {}
```

When JSON contains an `address` object, Jackson continues mapping the nested object into `AddressDto`. Java types and JSON structures must be compatible; if JSON supplies an object where a number is expected or vice versa, mapping may fail.

### 4.2. Collections and maps

JSON arrays typically map into `List<T>` or a compatible collection. JSON objects can map into `Map<K, V>` when property names and value types are compatible.

```java
List<UserDto> users = mapper.readValue(
    json,
    new TypeReference<List<UserDto>>() {}
);

Map<String, List<UserDto>> groups = mapper.readValue(
    json,
    new TypeReference<Map<String, List<UserDto>>>() {}
);
```

When using generics, pass full element types via `TypeReference` or build a `JavaType`. Passing only `List.class` loses element type information.

### 4.3. Records and constructors

Java records suit immutable DTOs:

```java
public record CreateUserRequest(String username, String email) {}
```

Jackson can use record components and canonical constructors to instantiate records. For regular classes with multiple constructors or special initialization rules, `@JsonCreator` and `@JsonProperty` may be needed to specify the constructor/factory method and its parameters.

Do not assume every class can be instantiated with an empty constructor. Determine whether a type is designed to be mutable or immutable and choose the matching mapping approach.

### 4.4. Dates/times and extended data types

Types in `java.time` such as `LocalDate`, `Instant`, and `OffsetDateTime` usually require Jackson's Java Time support module. In Jackson 2.x, the common module is `jackson-datatype-jsr310` with `JavaTimeModule`.

Standalone configuration example:

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule());
```

For APIs, agree on date/time formats, time zones, and precision. ISO-8601 is a common choice, yet the API contract must specify which temporal type is sent and what time zone semantics apply. Do not use `double` to represent money; use a suitable decimal type like `BigDecimal` when exact values must be preserved.

In Spring Boot, modules and `ObjectMapper` are usually configured via auto-configuration. Prefer injecting the Spring-managed bean to keep configuration uniform. In standalone Java apps, declare the dependency and register required modules according to your project's Jackson version.

## 5. APIs to Learn First

### 5.1. Initializing the mapper and basic read/write

In a standalone application, you can start with:

```java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(
    new UserDto(42L, "An", true, null)
);

UserDto user = mapper.readValue(json, UserDto.class);
```

Methods to recognize:

| Method | Purpose |
| --- | --- |
| `writeValueAsString(value)` | Serializes into a JSON string |
| `writeValue(output, value)` | Writes JSON to an output target |
| `readValue(json, Type.class)` | Deserializes into a concrete type |
| `readValue(input, TypeReference)` | Deserializes while preserving generic types |
| `readTree(json)` | Reads JSON into the tree model |
| `treeToValue(node, Type.class)` | Converts a node into a Java type |
| `valueToTree(value)` | Converts a Java value into the tree model |

A default `ObjectMapper` may suffice for a first example, but real applications usually need modules and configuration. Finish configuring the mapper before sharing it across processing threads.

### 5.2. Reading data with an unknown structure

Use the tree model when only a few fields need to be accessed:

```java
JsonNode root = mapper.readTree(json);

String city = root
    .path("address")
    .path("city")
    .asText(null);

boolean active = root.path("active").asBoolean(false);
```

`path` provides safer access than `get` when intermediate nodes do not exist; the result can be a `MissingNode`. When you need to distinguish a missing field from a field with a null value, check `isMissingNode()` and `isNull()` instead of immediately converting to a Java value.

### 5.3. When to use the streaming API?

Data binding typically reads the entire mapped structure into memory. For very large JSON documents, per-record processing, or token-order control, the streaming API may be more suitable.

```java
JsonFactory factory = new JsonFactory();

try (JsonParser parser = factory.createParser(inputStream)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();
        // Process the current token according to the expected data structure.
    }
}
```

`JsonParser` reads tokens such as `START_OBJECT`, `FIELD_NAME`, `VALUE_STRING`, and `END_OBJECT`. `JsonGenerator` does the reverse: emits tokens to write JSON. The streaming API requires more manual structural state management, so do not start learning Jackson with this API if your immediate goal is simply reading requests into DTOs.

## 6. Common Annotations

Annotations serve as metadata guiding Jackson on how to map. They do not replace DTO design and do not replace business validation.

| Annotation | Primary Meaning |
| --- | --- |
| `@JsonProperty("user_name")` | Specifies the JSON name for a property |
| `@JsonAlias({"name", "userName"})` | Accepts alternative names when reading JSON |
| `@JsonIgnore` | Ignores a property during mapping per annotation rules |
| `@JsonInclude(JsonInclude.Include.NON_NULL)` | Omits null properties when writing JSON |
| `@JsonFormat` | Specifies formatting or representation in supported contexts |
| `@JsonCreator` | Specifies the constructor or factory method used to instantiate an object |
| `@JsonValue` | Uses the specified value as the object's JSON representation |
| `@JsonTypeInfo` and `@JsonSubTypes` | Declares metadata and subtypes for polymorphic mapping |

Example renaming a property:

```java
public record UserResponse(
    long id,
    @JsonProperty("display_name") String displayName
) {}
```

`@JsonAlias` is useful when an API needs to read both old and new field names during a field-renaming transition. Aliases primarily assist reading; the canonical name when writing is still governed by configuration/the primary property.

`@JsonInclude` controls output data; it does not determine whether incoming data is valid. `@JsonIgnore` must also be used carefully because it can drop data on both read and write directions depending on how Jackson applies annotations and configuration.

## 7. Configurations to Understand Before Using in an Application

Do not copy a large configuration block without knowing how each option affects the JSON contract. Review these groups:

- **Property naming**: default names, snake_case, or another convention.
- **Unknown properties**: whether JSON fields undeclared in the DTO are ignored or trigger an error. The relevant option is `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`. Default behavior may differ when using Spring Boot configuration; check the actual configuration in effect.
- **Null and missing values**: how null properties, absent properties, and default values are handled.
- **Date/time**: modules, formatting, time zones, and precision.
- **Enums**: mapped by name, custom value, or another rule; define clear behavior for unrecognized values.
- **Visibility**: which fields, getters, setters, or constructors Jackson is allowed to see.
- **Inclusion**: whether null or default-value properties are written to JSON.
- **Coercion**: whether implicit conversion between data types is allowed.

Each option can impact compatibility between client and server versions. For public APIs, treat mapping rules as part of the data contract and test against real sample JSON.

## 8. Common Errors and How to Locate Them

Jackson errors usually fall into one of three groups:

1. **JSON syntax errors**: invalid commas, braces, strings, or escapes. These are parse errors occurring before DTO mapping.
2. **Type/structure mismatch errors**: JSON has an object where a number is expected, an array where an object is expected, or a value cannot be converted to the target Java type. These errors often surface as mapping errors such as `MismatchedInputException`.
3. **Type definition or configuration errors**: Jackson cannot find a way to instantiate an object, lacks an appropriate serializer/deserializer, or has inconsistent annotation/module configuration. One example is `InvalidDefinitionException`.

Other errors such as unrecognized properties may surface as `UnrecognizedPropertyException` depending on configuration.

When troubleshooting errors, determine:

- Is the input JSON syntactically valid?
- Which property path caused the error?
- What is the actual JSON type vs. the expected Java type?
- Does the DTO have matching constructors, record components, getters/setters, or annotations?
- Are required modules registered?
- Does a standalone mapper's configuration match the mapper configuration in Spring Boot?

Do not catch all errors and return an empty DTO. That hides invalid input data and can let the application proceed with corrupted state. Translate parse/mapping errors into appropriate responses at API boundaries while retaining necessary diagnostic details in logs without exposing sensitive data.

## 9. Recommended Learning Sequence for Jackson

Learning in the order below helps each step build upon concepts from the previous one.

### Step 1 — Review JSON and Java data types

Master objects, arrays, strings, numbers, booleans, null, and nested objects; also review classes, records, enums, collections, and generics in Java.

**Expected outcome:** look at sample JSON and sketch out the corresponding DTO or Java structure.

### Step 2 — Understand serialization and deserialization

Distinguish the two conversion directions. Practice converting a simple DTO to JSON and reading JSON back.

**Expected outcome:** use `writeValueAsString` and `readValue` with a class or record.

### Step 3 — Grasp the three layers: core, annotations, and databind

Understand each artifact's role, why `ObjectMapper` builds on parser/generator, and how annotations supply metadata.

**Expected outcome:** know which layer an API belongs to and when to consult that layer's documentation.

### Step 4 — Mapping nested objects, collections, and generics

Practice nested DTOs, `List<T>`, `Map<K,V>`, and `TypeReference`. Pay attention to type erasure.

**Expected outcome:** read JSON containing lists and nested structures while preserving accurate element types.

### Step 5 — Annotations and property naming conventions

Learn `@JsonProperty`, `@JsonAlias`, `@JsonIgnore`, `@JsonInclude`, and `@JsonCreator`. Practice mapping Java names that differ from JSON names.

**Expected outcome:** express a JSON contract without renaming classes/properties just to match payloads.

### Step 6 — Mapper configuration and modules

Explore unknown properties, null, enums, dates/times, naming strategies, and modules. If using Spring Boot, inspect the actual `ObjectMapper` bean and auto-configuration.

**Expected outcome:** explain why the same DTO can produce different results under two different mapper configurations.

### Step 7 — Tree model

Use `readTree`, `JsonNode`, `ObjectNode`, and `ArrayNode` to read or modify JSON with flexible structures.

**Expected outcome:** extract optional fields, distinguish missing/null, and modify a branch without creating DTOs for the entire payload.

### Step 8 — Mapping errors, testing, and data contracts

Test malformed JSON, wrong types, missing fields, unknown fields, nulls, misformatted dates/times, and unrecognized enums. Test both read and write directions.

**Expected outcome:** identify error categories and write tests protecting the JSON shapes supported by the application.

### Step 9 — Custom serializers/deserializers and polymorphism

Only after understanding default mapping, learn how to customize a type's representation, register custom modules, and map subtypes.

**Expected outcome:** implement well-scoped custom rules; understand the security risks when external data dictates subtypes.

### Step 10 — Streaming API and targeted optimization

Learn parsers, generators, and tokens when data size, memory, or stream control requires it.

**Expected outcome:** know how to choose among data binding, tree model, and streaming based on data shape and processing requirements.

## 10. Comprehensive Practice Exercise

Create request and response DTOs for a user management feature. Input JSON contains basic info, a list of roles, and a nested address. Perform the following in order:

1. Serialize a record into JSON.
2. Deserialize JSON into a record.
3. Deserialize a list of records using `TypeReference`.
4. Rename a property using `@JsonProperty` and test reading the old name using `@JsonAlias`.
5. Read an optional field using `JsonNode`; distinguish a missing field from a null field.
6. Add a date/time field and register `JavaTimeModule`.
7. Write tests for valid JSON, wrong types, invalid date/time, and unrecognized fields.
8. If the payload has multiple subtypes, describe a discriminator and allow only defined subtypes.
9. If the data is very large, explain which parts can be processed with streaming instead of binding everything into one object graph.

The exercise is complete when you can explain each mapping decision, not merely when the program runs successfully on a single sample JSON.

## 11. Principles to Keep When Working with Jackson

- Use explicit DTOs at API boundaries; keep domain models independent of JSON shapes when the two models serve different purposes.
- Reuse a configured mapper. In Spring Boot, prefer injecting the managed bean rather than creating multiple mappers with differing configurations.
- Register necessary modules consistently, especially for dates/times and extended data types.
- Preserve generic type information when deserializing collections using `TypeReference` or `JavaType`.
- Explicitly define how unknown fields, nulls, missing fields, enums, and dates/times are handled.
- Test JSON as a contract: field names, data types, boundary values, and compatibility.
- Add custom serializers/deserializers only when standard mapping cannot meet requirements.
- Never arbitrarily enable default typing for untrusted data.
- Do not mistake mapping for business validation. After Jackson creates the DTO, the application must still validate data and authorize the operation.

Jackson becomes much easier to learn when you consistently ask: is the data currently in JSON or Java form, how much of the structure is known, and what level of control is needed? The answers lead directly to the right choice of data binding, tree model, or streaming API.
