# Reading Multi-Level Nested Generic Structures

In many systems, JSON does not have a fixed structure consisting of just a few simple properties. A document may contain objects inside objects, arrays containing objects, objects containing arrays, or multiple layers of nested collections. Sometimes an application only knows part of the schema; other times it must read dynamic payloads from partner APIs, configuration, or message queues.

Jackson supports those situations in several ways: mapping into strongly typed DTOs/records, using generic types like Map and List, preserving type information with TypeReference or JavaType, or reading the JSON tree with JsonNode.

This lesson focuses on reading **multi-level nested generic structures**: how to describe target types, how to preserve generic types at runtime, how to access deeply nested data, and how to choose between generic models and concrete typed models.

## 1. Recognizing Multi-Level Nested Structures

Consider a JSON document describing departments, members, skills, and metadata:

```json
{
  "organization": "Northwind",
  "departments": [
    {
      "name": "Engineering",
      "members": [
        {
          "id": 101,
          "name": "An",
          "skills": ["Java", "Spring"]
        },
        {
          "id": 102,
          "name": "Binh",
          "skills": ["SQL", "Docker"]
        }
      ],
      "budgets": {
        "2025": 120000,
        "2026": 145000
      }
    },
    {
      "name": "Support",
      "members": [],
      "budgets": {}
    }
  ],
  "metadata": {
    "source": "directory-service",
    "tags": ["internal", "active"],
    "flags": {
      "verified": true,
      "archived": false
    }
  }
}
```

The structure above has multiple layers:

- The root is an object.
- `departments` is an array.
- Each element of `departments` is an object.
- `members` is an array of objects inside each department.
- `skills` is an array of strings inside each member.
- `budgets` is an object containing numbers.
- `metadata` is an object containing scalars, an array, and a nested object.

To read the document properly, each layer must be accurately described. Simply declaring the root as `Map` or `Object` does not mean the program automatically knows the concrete type of every child element.

### 1.1. Data Type Map

Parts of the structure can be represented using Java types as follows:

| JSON Location | Usable Java Type |
| --- | --- |
| Root object | `Map<String, Object>` or DTO |
| `departments` | `List<Map<String, Object>>` or `List<DepartmentDto>` |
| `members` | `List<Map<String, Object>>` or `List<MemberDto>` |
| `skills` | `List<String>` |
| `budgets` | `Map<String, Integer>` or `Map<String, BigDecimal>` |
| `metadata.flags` | `Map<String, Boolean>` |
| `metadata.tags` | `List<String>` |

Each collection layer needs to preserve element type information. For example, `List` alone does not indicate whether elements are objects, strings, or numbers. `Map` also needs key and value types if strongly typed mapping is desired.

## 2. Reading Generic Structures into Map and List

When the schema changes or the application only needs part of the data, generic structures can be used:

- JSON object → `Map`.
- JSON array → `List`.
- JSON string → `String`.
- JSON boolean → `Boolean`.
- JSON number → an appropriate numeric type.
- JSON null → Java `null`.

This is Jackson's **untyped deserialization** mechanism. Child Java types are chosen based on JSON tokens and mapper configuration rather than pre-declared DTOs.

### 2.1. Reading the Root Object into a Map

Use `TypeReference` to declare the generic type:

```java
ObjectMapper mapper = new ObjectMapper();

Map<String, Object> document = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
```

The root object is mapped into a Map. The `organization` property can be a String; `departments` is a List; `metadata` is a nested Map.

You can retrieve top-level data:

```java
String organization = (String) document.get("organization");

Object rawDepartments = document.get("departments");
Object rawMetadata = document.get("metadata");
```

Because the values are typed as `Object`, casting should be based on the schema or runtime type checks. Do not cast blindly if the JSON comes from an untrusted source or if the schema can change.

### 2.2. Accessing Arrays of Objects Inside a Map

With a known structure, you can check and cast:

```java
Object rawDepartments = document.get("departments");

if (rawDepartments instanceof List<?> departments) {
    for (Object rawDepartment : departments) {
        if (!(rawDepartment instanceof Map<?, ?> department)) {
            throw new IllegalArgumentException(
                "Each department must be a JSON object"
            );
        }

        Object rawName = department.get("name");
        Object rawMembers = department.get("members");

        System.out.println(rawName);
        System.out.println(rawMembers);
    }
}
```

Using the `?` wildcard during checks keeps the compiler from assuming keys/values already have concrete types. After checking, the program reads and validates each value.

For a JSON object read into a Map, keys default to String because property names in JSON objects are always strings. Values can be scalars, Maps, Lists, or null.

### 2.3. Accessing Multiple Levels

Example retrieving the skills list of the first member in the first department:

```java
List<?> departments = (List<?>) document.get("departments");

Map<?, ?> firstDepartment = (Map<?, ?>) departments.get(0);

List<?> members = (List<?>) firstDepartment.get("members");

Map<?, ?> firstMember = (Map<?, ?>) members.get(0);

List<?> skills = (List<?>) firstMember.get("skills");
```

The code demonstrates traversing through layers, but every cast assumes the payload has the exact structure and is non-empty. In a real application, check:

- Does the property exist?
- Is the value null?
- Is the value the right Map/List kind?
- Does the Array/List have an element at the accessed index?
- Does the element match the expected shape?

A long chain of casts easily causes `NullPointerException` or `ClassCastException` when the schema changes. When traversing multi-level dynamic data, consider type-checking helper methods or using JsonNode.

## 3. Preserving Generic Types with TypeReference

Java uses **type erasure**: generic information for types such as `List<MemberDto>` is erased from the Class object at runtime. Therefore, `List.class` cannot tell Jackson that the elements inside are `MemberDto`.

`TypeReference<T>` solves this by preserving generic type information inside an anonymous subclass.

### 3.1. Single-Level Nested Generics

Example where the JSON is an array of products:

```json
[
  {"id": 1, "name": "Keyboard"},
  {"id": 2, "name": "Mouse"}
]
```

Declaration:

```java
public record ProductDto(long id, String name) {}

List<ProductDto> products = mapper.readValue(
    json,
    new TypeReference<List<ProductDto>>() {}
);
```

Jackson receives both the collection type and the element type. Each object in the array is instantiated as a `ProductDto`.

### 3.2. Multi-Level Nested Generics

Complex structures can be declared directly:

```java
Map<String, List<ProductDto>> productsByCategory =
    mapper.readValue(
        json,
        new TypeReference<Map<String, List<ProductDto>>>() {}
    );
```

Or:

```java
List<Map<String, List<Integer>>> scores =
    mapper.readValue(
        json,
        new TypeReference<List<Map<String, List<Integer>>>>() {}
    );
```

Read the type interpretation from the inside out:

- `Integer` is the element type in the deepest List.
- `List<Integer>` is the value of the Map.
- `Map<String, List<Integer>>` is the element of the outermost List.

Clear variable naming and line breaks help avoid mixing up generic argument ordering when a structure has three or four levels.

### 3.3. Mapping the Example Structure to a Generic Map

For the organization document at the start of the lesson, you can read the whole document as:

```java
Map<String, Object> document = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
```

Afterward, the inner elements remain untyped. If you need strongly typed nested reading, you can model the entire structure with DTOs or use concrete generics for the known parts.

For example, reading just the budgets part with explicit types:

```java
Map<String, Integer> budgets = mapper.readValue(
    budgetsJson,
    new TypeReference<Map<String, Integer>>() {}
);
```

If budget values have decimal parts or require high precision, change the value type to `BigDecimal`.

### 3.4. Generic Wrapper Containing Another Generic Type

APIs often wrap data in a response envelope:

```java
public record ApiResponse<T>(
    boolean success,
    T data,
    String message
) {}
```

If `data` is a list of products, the full type is `ApiResponse<List<ProductDto>>`:

```java
ApiResponse<List<ProductDto>> response = mapper.readValue(
    json,
    new TypeReference<ApiResponse<List<ProductDto>>>() {}
);
```

Do not pass `ApiResponse.class` and cast `data` to List afterward. When the type parameter is lost, Jackson has to use untyped representations for the data portion.

This is one of the cases where TypeReference is most useful: generic wrappers, generic data, and nested collections can all be described in one complete type.

## 4. Building Nested Types with JavaType

`TypeReference` is convenient when the target type is known at coding time. When the type needs to be created dynamically from classes or configuration parameters, use `JavaType` and `TypeFactory`.

### 4.1. Creating a Collection Type

```java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType productListType = typeFactory.constructCollectionType(
    List.class,
    ProductDto.class
);
```

Then pass the JavaType to `readValue`:

```java
List<ProductDto> products = mapper.readValue(json, productListType);
```

### 4.2. Creating a Map Containing a List

For example, the target type is `Map<String, List<ProductDto>>`:

```java
JavaType productListType = typeFactory.constructCollectionType(
    List.class,
    ProductDto.class
);

JavaType productsByCategoryType = typeFactory.constructMapType(
    Map.class,
    typeFactory.constructType(String.class),
    productListType
);

Map<String, List<ProductDto>> result =
    mapper.readValue(json, productsByCategoryType);
```

`constructMapType` accepts key and value types as JavaType instances, allowing previously created types to be composed.

### 4.3. Creating a Generic Wrapper

With `ApiResponse<T>`, you can create a parametric type:

```java
JavaType productListType = typeFactory.constructCollectionType(
    List.class,
    ProductDto.class
);

JavaType responseType = typeFactory.constructParametricType(
    ApiResponse.class,
    productListType
);

ApiResponse<?> response = mapper.readValue(json, responseType);
```

When an explicit compile-time type is needed, TypeReference is more readable. JavaType is suitable when the type is determined at runtime, such as a framework receiving a class and needing to wrap it in a List or ApiResponse.

### 4.4. Comparing TypeReference and JavaType

| Criterion | TypeReference | JavaType |
| --- | --- | --- |
| Declaration | Anonymous subclass retaining generic signature | Created via TypeFactory |
| Writing nested types directly | Very convenient | Requires composing each type |
| Dynamic type construction | More limited | Suitable |
| Use in application code | Clear when types are already known | Good for generic helpers/frameworks |
| Preserves generics | Yes | Yes |

There is no need to convert every declaration to JavaType. Choose the clearest expression for the situation: for fixed types, TypeReference is usually shorter; for dynamic types, JavaType is more flexible.

## 5. Using Nested DTOs When the Schema Is Stable

Generic maps are useful for dynamic data, but not always the best choice. If the schema is known and controlled, nested DTOs/records make code more type-safe.

With the organization JSON from the beginning of the lesson, you can model:

```java
public record MemberDto(
    long id,
    String name,
    List<String> skills
) {}

public record DepartmentDto(
    String name,
    List<MemberDto> members,
    Map<String, BigDecimal> budgets
) {}

public record MetadataDto(
    String source,
    List<String> tags,
    Map<String, Boolean> flags
) {}

public record OrganizationDto(
    String organization,
    List<DepartmentDto> departments,
    MetadataDto metadata
) {}
```

Reading:

```java
OrganizationDto organization = mapper.readValue(
    json,
    OrganizationDto.class
);
```

Jackson follows the DTO structure from the root down into nested components. Each level has a concrete type, giving better compiler and IDE support when accessing fields:

```java
String firstDepartmentName =
    organization.departments().get(0).name();

String firstMemberName =
    organization.departments()
        .get(0)
        .members()
        .get(0)
        .name();
```

Access code still needs to check for empty or null Lists if the contract allows those cases. Explicit types do not by themselves guarantee the payload is business-valid.

### 5.1. When to Use DTOs vs. Maps?

| Scenario | Suitable Choice |
| --- | --- |
| Stable schema, contract owned by application | DTO/record |
| Need to access many deep properties with clear types | Nested DTO/record |
| Part of payload is dynamic, part is known | DTO combined with Map or JsonNode |
| User-extensible arbitrary configuration | Map or JsonNode |
| Need to read only a few branches in an unstable payload | JsonNode |
| Processing large data token by token | Streaming API |

A hybrid model often makes sense:

```java
public record PartnerMessage(
    String eventType,
    String eventId,
    JsonNode payload,
    Map<String, Object> metadata
) {}
```

Envelope fields are strongly typed, while payload is kept as a tree for processing according to event type.

## 6. Reading Dynamic Structures with JsonNode

`JsonNode` is a good option when the schema is not fully known or data needs to be inspected at multiple levels before deciding how to bind.

### 6.1. Reading a JSON Tree

```java
JsonNode root = mapper.readTree(json);
```

For a JSON object, root is an ObjectNode; for an array, root is an ArrayNode. Inner values are represented by their corresponding node types.

You can navigate deeply with `path`:

```java
JsonNode firstSkill = root
    .path("departments")
    .path(0)
    .path("members")
    .path(0)
    .path("skills")
    .path(0);

String skill = firstSkill.asText(null);
```

`path` returns a MissingNode when a path does not exist, so chained accesses do not immediately throw NullPointerException. Still, check MissingNode and NullNode if the two cases have different meanings.

### 6.2. Distinguishing Missing and Null at Every Level

Suppose JSON may or may not have metadata:

```json
{
  "metadata": null
}
```

And another payload lacks the metadata property:

```json
{}
```

You can distinguish them:

```java
JsonNode metadata = root.path("metadata");

if (metadata.isMissingNode()) {
    // Property does not appear in JSON.
} else if (metadata.isNull()) {
    // Property appears but has value null.
} else if (metadata.isObject()) {
    // Property is an object.
}
```

Do not simply call `asText`, `asInt`, or `asBoolean` and treat the default return value as proof of a valid property. Conversion methods may return default values when the node is unsuitable.

### 6.3. Traversing Generic Objects and Arrays

Traversing object fields:

```java
JsonNode metadata = root.path("metadata");

if (metadata.isObject()) {
    Iterator<Map.Entry<String, JsonNode>> fields =
        metadata.fields();

    while (fields.hasNext()) {
        Map.Entry<String, JsonNode> field = fields.next();

        String fieldName = field.getKey();
        JsonNode fieldValue = field.getValue();

        System.out.println(fieldName + ": " + fieldValue);
    }
}
```

Traversing array elements:

```java
JsonNode departments = root.path("departments");

if (departments.isArray()) {
    for (JsonNode department : departments) {
        String name = department.path("name").asText(null);
        System.out.println(name);
    }
}
```

The tree model lets you check node types at each level before accessing deeper fields. This is especially useful when data can be missing, null, or vary in structure across versions.

### 6.4. Using JSON Pointer for Deep Access

When the path is known, you can use JSON Pointer:

```java
JsonNode node = root.at("/departments/0/members/1/name");
```

The pointer starts with a slash. Each segment is a property name or array index. Certain characters in property names must be escaped:

- `~1` represents a slash `/`.
- `~0` represents a tilde `~`.

If the path does not exist, `at` returns MissingNode. Check `isMissingNode()` before converting the node to a Java type.

## 7. Converting Between Tree, Map, and DTO

A common workflow is reading data generically first, then converting a recognized branch into a DTO.

### 7.1. Tree Node to DTO

```java
JsonNode departmentNode = root.path("departments").path(0);

if (departmentNode.isObject()) {
    DepartmentDto department = mapper.treeToValue(
        departmentNode,
        DepartmentDto.class
    );
}
```

`treeToValue` converts a node into a concrete Java type. Check the root shape first to avoid binding an array or scalar into an incompatible DTO.

### 7.2. Map to DTO

```java
Map<String, Object> rawData = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);

OrganizationDto organization = mapper.convertValue(
    rawData,
    OrganizationDto.class
);
```

`convertValue` is useful when data is already in memory and needs to be converted to a target type. It uses the databind mechanism without requiring the application to serialize to JSON text and read back.

However, `convertValue` does not replace validation. If the Map structure has incorrect types or missing required fields, the operation can still fail or produce default values depending on the type and configuration.

### 7.3. DTO to Tree or Map

In the reverse direction:

```java
JsonNode tree = mapper.valueToTree(organization);

Map<String, Object> generic = mapper.convertValue(
    organization,
    new TypeReference<Map<String, Object>>() {}
);
```

Use `valueToTree` when you want to manipulate the JSON tree. Use `convertValue` when you need a generic Java representation such as Map/List.

## 8. Numeric Types and Keys in Generic Structures

When reading into `Object`, untyped Map, or untyped List, Jackson must choose Java types for scalars.

### 8.1. Default Numeric Types

Typically, integers are mapped to the smallest type that can hold the value, such as Integer, Long, or BigInteger; decimal numbers are usually mapped to Double.

If control is needed, you can use these features:

```java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
    .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
    .build();
```

- `USE_BIG_DECIMAL_FOR_FLOATS` requests using BigDecimal for floating-point numbers in untyped contexts.
- `USE_BIG_INTEGER_FOR_INTS` requests using BigInteger for integers in untyped contexts.

These features affect how numbers are represented when Jackson does not yet have a concrete target type. If a DTO declares a property as Long or BigDecimal, the property type remains the primary basis for mapping.

For monetary data or high-precision numbers, declare concrete types instead of relying on a Map's default numeric types.

### 8.2. JSON Object Keys

Property names in JSON objects are always strings. Therefore, when reading into `Map<String, Object>`, keys are Strings.

Example:

```json
{
  "101": "An",
  "102": "Binh"
}
```

You can ask Jackson to map keys to another type:

```java
Map<Long, String> usersById = mapper.readValue(
    json,
    new TypeReference<Map<Long, String>>() {}
);
```

Jackson uses a key deserializer to convert text property names into the declared key type. If a key cannot be converted to the target type, mapping will fail.

For complex object keys or custom representation rules, a custom key serializer/deserializer is needed, or change the JSON into an array of entries:

```json
[
  {"key": {"region": "VN", "type": "USER"}, "value": "active"}
]
```

A JSON object is not a suitable structure for representing multi-attribute keys without a clear conversion convention.

## 9. Reading Nested Structures from InputStream and Writing to OutputStream

For large files or HTTP bodies, you can read from an InputStream instead of loading everything into a String:

```java
try (InputStream input = Files.newInputStream(path)) {
    Map<String, Object> document = mapper.readValue(
        input,
        new TypeReference<Map<String, Object>>() {}
    );
}
```

Write directly to an OutputStream:

```java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, document);
}
```

Using streams avoids creating another large JSON string in the application. However, if you read the whole payload into a Map/List or DTO, the entire object graph is still held in memory. InputStream does not automatically turn data binding into streaming token processing.

If you need to process very large documents without holding the whole object graph, consider JsonParser/JsonGenerator and process elements one by one. Choose the reading approach based on data size, random-access needs, and processing requirements.

## 10. Common Mistakes with Multi-Level Nested Structures

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Deep element access throws ClassCastException | Wrong cast to Map, List, or scalar type | Check types at each level before casting |
| NullPointerException when accessing a property | Property is missing or null | Distinguish missing/null and check before using |
| Array elements become Map instead of DTO | Used raw List or Object | Declare full TypeReference/JavaType |
| Generic wrapper has untyped Map/List for data | Passed only ApiResponse.class | Pass full ApiResponse<T> via TypeReference or JavaType |
| Number has unexpected type | Untyped mapping chose default numeric type | Declare concrete types or enable appropriate numeric features |
| Map key fails to convert | Property name cannot parse into key type | Check key type or provide a key deserializer |
| Deep node access returns default value | Used asText/asInt without checking node | Check isMissingNode/isNull and node kind |
| Payload with new schema fails | Strict DTO lacks new fields or disallows unknown properties | Explicitly decide whether to ignore unknown fields or update DTO |
| Very large JSON causes memory pressure | Bound entire payload into Map/List/DTO graph | Use streaming to process incrementally |

When debugging, identify the exact property path causing the error. If the exception has a path reference, use it to locate the object/array level where the data type mismatches. Do not just look at the last line of the stack trace and "fix" it by casting to Object.

## 11. Workflow for Choosing a Data Reading Model

You can use the following workflow:

1. **Fixed schema owned by the application?** Use nested DTOs/records.
2. **Generic schema with known generic types?** Use TypeReference or JavaType.
3. **Schema with dynamic parts needing multi-level checks?** Use JsonNode.
4. **Only need generic Map/List data?** Use Map<String, Object> or Object with explicit type checks.
5. **Types need to be built at runtime?** Use TypeFactory to create JavaType.
6. **Large data needing sequential processing?** Use streaming parser/generator or an appropriate MappingIterator.

Do not choose Map simply because the JSON has many levels. If the schema is stable, nested DTOs reduce casting, clarify the contract, and catch errors earlier.

## 12. Hands-On Practice Exercise

Use the organization JSON at the start of the lesson to practice:

1. Read the entire document into Map<String, Object>.
2. Access departments and members, checking types at each level before casting.
3. Read only departments into List<DepartmentDto> using TypeReference.
4. Declare OrganizationDto, DepartmentDto, and MemberDto as records and bind the entire JSON.
5. Create the type Map<String, List<MemberDto>> using TypeReference.
6. Create the same type using JavaType and TypeFactory.
7. Read the root into JsonNode; check for objects, arrays, null, and missing fields.
8. Use JSON Pointer to get the skills of the second member.
9. Convert a department node into DepartmentDto using treeToValue.
10. Test a key that cannot convert to Long in Map<Long, String>.
11. Test large integers and decimals with untyped number features.
12. Write the result to an OutputStream and compare with writeValueAsString.

The exercise is complete when you can explain how Jackson represents each JSON level, identify the generic type of each collection, and choose the right model among DTO, Map/List, JsonNode, and streaming.

## 13. Key Takeaways

- Nested JSON structures require Java types that accurately describe every level of objects, arrays, and scalars.
- Generic Maps/Lists use Object for values/elements when the schema is unknown, so type checks are required before casting.
- TypeReference preserves generic signatures at runtime for known nested types.
- JavaType and TypeFactory are suitable when dynamic generic types need to be built.
- Nested DTOs/records are the clearest choice when the schema is stable.
- JsonNode supports traversing, inspecting, and converting multi-level dynamic structures.
- MissingNode differs from NullNode; an absent property differs from a property with value null.
- Untyped numbers and Map keys follow specific conversion rules; declare concrete types when precision is needed.
- Reading from InputStream does not equate to streaming token processing if the entire object graph is still bound.
- For very large data, consider parser/generator or iterators for sequential processing.

When reading multi-level nested generic structures, describe types from the inside out, preserve complete generic types, and verify each level before accessing or converting data.
