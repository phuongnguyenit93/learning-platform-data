# Distinguishing Typed Maps from Untyped Objects

When reading JSON with Jackson, an application can choose a concretely typed Java model, such as Map<String, Customer>, or ask Jackson to read data into the general Object type. Both approaches can represent a JSON object, but they differ in how much type information Jackson can use.

**A typed Map** explicitly specifies the key and value types, helping Jackson convert each value according to a defined Java type. **Untyped objects** typically use Object, Map<String, Object>, or Map.class; Jackson has to infer the Java structure from the JSON shape and usually creates Map, List, and scalar types such as String, Boolean, and numeric types.

Distinguishing the two approaches helps you choose the right model when reading API data, handle flexible JSON, convert data, and avoid runtime cast errors.

## 1. JSON Objects and Ways to Represent Them in Java

A JSON object is a collection of property-name and value pairs:

~~~json
{
  "user-01": {
    "id": 1,
    "name": "Mai"
  },
  "user-02": {
    "id": 2,
    "name": "An"
  }
}
~~~

If every value is always a User, you can model it as Map<String, User>. If the type of each value is not known in advance, you can read it into Map<String, Object>.

~~~java
Map<String, User> usersByCode;
Map<String, Object> data;
~~~

Both declarations have String keys, but different value types:

| Java Type | Meaning |
|---|---|
| Map<String, User> | Each value must be mapped to User |
| Map<String, List<User>> | Each value must be a list of User |
| Map<String, Integer> | Each value must be an Integer |
| Map<String, Object> | Each value can be a different data type |
| Map or Map.class | Raw map, declaring no key/value types at the generic level |
| Object | Jackson automatically picks a Java representation based on the JSON value kind |

In Java, generic types help the compiler check how data is used. When passing a target type to Jackson, generic types also tell it which object to create for each value.

## 2. Reading a Typed Map with TypeReference

Suppose the JSON is an object where each key is a user code and each value is an object structured as User:

~~~json
{
  "U01": {
    "id": 1,
    "name": "Mai"
  },
  "U02": {
    "id": 2,
    "name": "An"
  }
}
~~~

Model:

~~~java
public class User {
    private Long id;
    private String name;

    public User() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

Reading into a typed Map:

~~~java
ObjectMapper mapper = new ObjectMapper();

Map<String, User> usersByCode = mapper.readValue(
    json,
    new TypeReference<Map<String, User>>() {}
);

User user = usersByCode.get("U01");
System.out.println(user.getName());
~~~

TypeReference preserves the generic information Map<String, User> via an anonymous subclass. Jackson knows keys are String and each value is User, so it creates a User for each child object. The application can call getName() directly without casting from Object.

If you declare the target variable as Map<String, User> but pass Map.class to readValue, the User information is lost at the Jackson boundary. The Java variable type on the left-hand side of the assignment is not used to infer the generic type for the read method.

~~~java
// Insufficient element type information:
Map<String, User> users = mapper.readValue(json, Map.class);
~~~

The code above may produce an unchecked assignment warning. Values are typically read according to untyped rules and become nested Maps instead of User. Use TypeReference or JavaType when generic types need to be preserved.

## 3. Reading Untyped Objects with Object

When the data type is unknown beforehand, you can ask Jackson to read into Object:

~~~java
Object value = mapper.readValue(json, Object.class);
~~~

Jackson uses the shape of the JSON to pick general Java types. With common default Jackson Databind configuration, untyped mapping looks like:

| JSON Value | Java Type Usually Created |
|---|---|
| Object {...} | Map, usually LinkedHashMap<String, Object> |
| Array [...] | List, usually ArrayList<Object> |
| String | String |
| Boolean | Boolean |
| Integer number | Integer, Long, or BigInteger depending on magnitude and configuration |
| Decimal number | Usually Double; BigDecimal can be used depending on configuration |
| null | null |

Example:

~~~java
String json = """
    {
      "name": "Mai",
      "age": 25,
      "active": true,
      "tags": ["java", "json"],
      "address": {
        "city": "Ho Chi Minh City"
      }
    }
    """;

Object value = mapper.readValue(json, Object.class);
~~~

The `value` object is usually a LinkedHashMap. Inside it, there may be:

- name: String.
- age: Integer if the value fits within range.
- active: Boolean.
- tags: ArrayList containing Strings.
- address: nested LinkedHashMap.

Jackson does not automatically instantiate an Address class or another domain DTO because the target type is only Object. It lacks information about which Java class that child object represents.

### Traversing Untyped Data

You can check types before using values:

~~~java
Object value = mapper.readValue(json, Object.class);

if (value instanceof Map<?, ?> root) {
    Object nameValue = root.get("name");
    if (nameValue instanceof String name) {
        System.out.println(name);
    }

    Object tagsValue = root.get("tags");
    if (tagsValue instanceof List<?> tags) {
        for (Object tag : tags) {
            System.out.println(tag);
        }
    }
}
~~~

Pattern matching with instanceof helps verify types before casting. This fits cases where JSON structure varies or certain fields can carry multiple value shapes.

## 4. Map<String, Object> Is Not a Map with a Concrete Value Type

Declaring Map<String, Object> appears to have a generic type, yet only the key type is concretely specified. Object means values can be any Java type Jackson produces under untyped rules.

~~~java
Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
~~~

The result may look like:

~~~text
Map<String, Object>
  ├── "name"    -> String
  ├── "age"     -> Integer
  ├── "active"  -> Boolean
  ├── "tags"    -> List<Object>
  └── "address" -> Map<String, Object>
~~~

This is a structure whose keys are typed while values remain untyped. It differs from Map<String, User>, where every value is converted into User.

Example accessing a child object:

~~~java
Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);

Object addressValue = data.get("address");
if (addressValue instanceof Map<?, ?> address) {
    Object cityValue = address.get("city");
    if (cityValue instanceof String city) {
        System.out.println(city);
    }
}
~~~

Do not write a direct cast if you are unsure about the data shape:

~~~java
Map<String, Object> address =
    (Map<String, Object>) data.get("address");
~~~

That cast can throw ClassCastException if address is null, a string, or another value. For untrusted data or non-fixed structures, check instanceof at each level.

## 5. Comparing Typed Maps, Untyped Maps, and Object

The three target types below represent different levels of type information:

~~~java
Map<String, User> typedUsers;
Map<String, Object> dynamicData;
Object arbitraryValue;
~~~

| Criterion | Map<String, User> | Map<String, Object> | Object |
|---|---|---|---|
| Key type | String | String | Not applicable if root is not a Map |
| Value type | User | Any untyped type | Any untyped type |
| JSON object at root | Map with String key, User value | Map with String key, dynamic value | Usually becomes LinkedHashMap |
| JSON array at root | Does not match typical target type | Does not match Map | Usually becomes ArrayList |
| Accessing User properties | Call User methods directly | Requires checking/casting | Requires checking/casting |
| Suitable for | Stable value structure | Object with flexible fields | Unknown root kind or dynamic data |

If you know the JSON is always an object with User values, use a typed Map. If each key can point to a string, number, array, object, or null, Map<String, Object> is more flexible. If the root itself can vary between object, array, and scalar, Object best expresses that indeterminacy.

## 6. Raw Maps and Lost Generic Types

Java allows declaring a raw Map:

~~~java
Map data = mapper.readValue(json, Map.class);
~~~

A raw Map provides neither key nor value types to the compiler or Jackson. For JSON objects, Jackson usually creates a Map containing String keys and untyped values. When retrieving a value, the result has type Object:

~~~java
Object customer = data.get("customer");
~~~

Compare with:

~~~java
Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
~~~

The second declaration still allows flexible values, but the compiler knows keys are String and helps prevent mistyped operations on keys. Therefore, avoid raw Maps in application code unless you must interact with a legacy API or a library without generic support.

Lists have the same issue:

~~~java
List values = mapper.readValue(jsonArray, List.class);
~~~

Jackson does not know elements should be User, so objects in the list typically become Maps. To get List<User>, use new TypeReference<List<User>>() {} or the corresponding JavaType.

## 7. Reading Concretely Typed Nested Maps

A Map can contain values that are collections or another Map. Example JSON grouping users by department:

~~~json
{
  "engineering": [
    {"id": 1, "name": "Mai"},
    {"id": 2, "name": "An"}
  ],
  "sales": [
    {"id": 3, "name": "Binh"}
  ]
}
~~~

Corresponding Java type:

~~~java
Map<String, List<User>> usersByDepartment = mapper.readValue(
    json,
    new TypeReference<Map<String, List<User>>>() {}
);
~~~

Jackson handles each level:

1. Root is a JSON object, corresponding to Map.
2. Department names become String keys.
3. Each value is a JSON array, corresponding to List<User>.
4. Each element of the array is a JSON object, mapped to User.

You can access the data without casting:

~~~java
List<User> engineers = usersByDepartment.get("engineering");
User firstEngineer = engineers.get(0);
System.out.println(firstEngineer.getName());
~~~

For deeper structures, TypeReference can describe multiple levels:

~~~java
Map<String, Map<String, List<User>>> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Map<String, List<User>>>>() {}
);
~~~

As types get deeper, DTOs or wrapper classes can make code easier to understand. Nested Maps fit when key names are dynamic data; if branches have fixed meanings, DTOs usually express the contract more clearly.

## 8. Using JavaType When Generic Types Are Created at Runtime

TypeReference is convenient when the target type is known at compile time. If the value type is passed as a parameter, you can create a JavaType with TypeFactory:

~~~java
JavaType mapType = mapper.getTypeFactory()
    .constructMapType(Map.class, String.class, User.class);

Map<String, User> users = mapper.readValue(json, mapType);
~~~

For a Map whose values are List<User>:

~~~java
TypeFactory typeFactory = mapper.getTypeFactory();

JavaType userListType = typeFactory
    .constructCollectionType(List.class, User.class);

JavaType usersByCodeType = typeFactory
    .constructMapType(
        Map.class,
        String.class,
        userListType
    );

Map<String, List<User>> usersByCode =
    mapper.readValue(json, usersByCodeType);
~~~

You can wrap this in a utility method:

~~~java
public <T> Map<String, T> readMap(
        String json,
        Class<T> valueType) throws JsonProcessingException {

    JavaType mapType = mapper.getTypeFactory()
        .constructMapType(Map.class, String.class, valueType);

    return mapper.readValue(json, mapType);
}
~~~

This method can read Map<String, User>, Map<String, Product>, or another value type. If the value is also a complex generic type, construct the value's JavaType first, then use the overload taking JavaType for key and value.

## 9. Maps with Non-String Keys

According to JSON syntax, object property names are always strings. However, Jackson can convert those string keys to a Java key type when the target type requires it.

JSON example:

~~~json
{
  "101": {"name": "Keyboard"},
  "205": {"name": "Mouse"}
}
~~~

You can read it into a Map with Integer keys:

~~~java
Map<Integer, Product> products = mapper.readValue(
    json,
    new TypeReference<Map<Integer, Product>>() {}
);
~~~

Jackson uses an appropriate key deserializer to convert property name "101" into Integer 101. Successful conversion depends on the key type and registered key deserializers. If a key cannot be converted into the target type, reading may fail.

Commonly supported key types can include String, numbers, enums, and types with corresponding key deserializers. For custom domain key types, you can register a KeyDeserializer to convert the JSON name into a key object:

~~~java
public class RegionCode {
    private final String value;

    public RegionCode(String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
~~~

Custom key deserializer:

~~~java
public class RegionCodeKeyDeserializer extends KeyDeserializer {
    @Override
    public Object deserializeKey(
            String key,
            DeserializationContext context) {
        return new RegionCode(key);
    }
}
~~~

Registering the key deserializer with a module:

~~~java
SimpleModule module = new SimpleModule();
module.addKeyDeserializer(
    RegionCode.class,
    new RegionCodeKeyDeserializer()
);

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(module);
~~~

When writing a Map with non-String keys, Jackson also needs a corresponding key serializer to convert the Java key into a JSON property name. A JSON object cannot hold a complex object as a key in the Java Map sense. If the key is a complex structure, represent the data as an array of objects with key and value fields:

~~~json
[
  {
    "key": {"country": "VN", "region": "HCM"},
    "value": 120
  }
]
~~~

## 10. Reading Untyped Structures with Numeric Precision

When a value is read into Object, Jackson has to pick a Java numeric type without an explicit user declaration. By default, integers are usually mapped to Integer or Long if within range; very large integers may become BigInteger. Numbers with decimal parts usually become Double.

If the application needs to preserve decimal precision, you can enable USE_BIG_DECIMAL_FOR_FLOATS:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
    .build();
~~~

If you need to represent unbounded integers with BigInteger or want Long for untyped integers, check USE_BIG_INTEGER_FOR_INTS and USE_LONG_FOR_INTS depending on your Jackson version:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
    .build();
~~~

These features primarily affect numbers read into untyped targets like Object or Number. If the target is already BigDecimal, Long, or Integer in a typed Map, Jackson converts according to that target type and related coercion rules.

Do not use Double for monetary data needing exact decimal precision. With typed Maps, declare the value as BigDecimal; with untyped Maps, enable appropriate features or perform controlled conversions after reading.

## 11. Object in DTOs and Maps with Object Values

A DTO may contain a property of type Object:

~~~java
public class Event {
    private String type;
    private Object payload;

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    public Object getPayload() {
        return payload;
    }

    public void setPayload(Object payload) {
        this.payload = payload;
    }
}
~~~

If the JSON is:

~~~json
{
  "type": "user-created",
  "payload": {
    "id": 12,
    "name": "Mai"
  }
}
~~~

When read as Event, payload is usually an untyped Map. Jackson does not automatically know payload should be User solely based on the value of type in another field. If you want payload to be a concrete type, there are several options:

- Use a generic class such as Event<User> and pass the full TypeReference.
- Use declared subtypes with explicit polymorphic metadata.
- Read payload into JsonNode and convert to the appropriate type based on the type field.
- Write a custom deserializer if the type selection rules involve multiple conditions.

Example using a generic wrapper:

~~~java
public class Event<T> {
    private String type;
    private T payload;

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }

    public T getPayload() {
        return payload;
    }

    public void setPayload(T payload) {
        this.payload = payload;
    }
}
~~~

~~~java
Event<User> event = mapper.readValue(
    json,
    new TypeReference<Event<User>>() {}
);
~~~

In this case, Jackson knows payload has type User from the generic type supplied for the root.

## 12. When Should You Use JsonNode Instead of Object?

If data does not yet have a fixed schema and the application needs to inspect the structure before deciding Java types, JsonNode is usually a better fit than Object or Map<String, Object>.

~~~java
JsonNode root = mapper.readTree(json);

JsonNode payload = root.path("payload");
if (payload.isObject()) {
    JsonNode idNode = payload.path("id");
    if (idNode.canConvertToLong()) {
        long id = idNode.longValue();
        System.out.println(id);
    }
}
~~~

JsonNode preserves the tree structure with separate nodes for object, array, string, number, boolean, and null. The application can check isObject(), isArray(), isTextual(), isNumber(), or isNull() without casting Java values from Object.

After determining the data type, you can convert the node to a DTO:

~~~java
User user = mapper.treeToValue(payload, User.class);
~~~

Or convert to a generic type with convertValue:

~~~java
Map<String, User> users = mapper.convertValue(
    root.get("users"),
    new TypeReference<Map<String, User>>() {}
);
~~~

JsonNode is useful when you need to read part of a JSON payload or when the structure varies by event type. If the structure is already known and stable, binding directly to a DTO or typed Map is usually simpler.

## 13. Converting from an Untyped Map to a Typed Map

An application might receive data through a generic layer first, then convert the needed portion to a concrete type. Jackson supports convertValue to convert between Java objects via databinding:

~~~java
Map<String, Object> raw = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);

Map<String, User> users = mapper.convertValue(
    raw,
    new TypeReference<Map<String, User>>() {}
);
~~~

convertValue is useful when the data source is already a Java object or Map and needs to be mapped to a target type. It does not require serializing to a JSON string and parsing back in two separate calls. However, conversion can still fail if the structure or values are incompatible with the target type.

You can convert an individual value:

~~~java
Object rawUser = raw.get("user");
User user = mapper.convertValue(rawUser, User.class);
~~~

If rawUser is a nested Map, Jackson can map that Map to User based on property names and types. Handle cases where rawUser is null or not the expected structure before converting.

## 14. Writing Typed Maps and Untyped Maps to JSON

When writing, both typed Maps and untyped Maps are serialized as JSON objects. Jackson iterates over entries and writes keys and values using their corresponding serializers.

Typed Map:

~~~java
Map<String, User> users = new LinkedHashMap<>();
users.put("U01", new User(1L, "Mai"));

String json = mapper.writeValueAsString(users);
~~~

Untyped Map:

~~~java
Map<String, Object> data = new LinkedHashMap<>();
data.put("name", "Mai");
data.put("age", 25);
data.put("tags", List.of("java", "json"));
data.put("address", Map.of("city", "Ho Chi Minh City"));

String json = mapper.writeValueAsString(data);
~~~

The output JSON is an object in both cases. The difference lies in the Java-side model and type information. With an untyped Map, each value can be a scalar, List, child Map, or DTO; Jackson writes according to the actual runtime type of the value. When reading back into Object or Map<String, Object>, objects and arrays become generic Maps and Lists again.

If a value is a DTO while the Map is declared as Map<String, Object>, Jackson can still write the DTO's properties using its runtime serializer. However, when reading back into Map<String, Object>, Jackson will not automatically restore the original DTO without explicit type information.

## 15. Maps Whose Values Are Interfaces or Abstract Classes

A Map with a generic type may not be enough to instantiate values if the value type is an interface or abstract class:

~~~java
Map<String, Payment> payments;
~~~

If Payment is an interface or abstract class, Jackson needs to know the concrete subtype for each value. You can declare polymorphic type metadata with a list of allowed subtypes:

~~~java
@JsonTypeInfo(
    use = JsonTypeInfo.Id.NAME,
    include = JsonTypeInfo.As.PROPERTY,
    property = "kind"
)
@JsonSubTypes({
    @JsonSubTypes.Type(value = CardPayment.class, name = "card"),
    @JsonSubTypes.Type(value = CashPayment.class, name = "cash")
})
public abstract class Payment {
    // Common properties
}
~~~

JSON:

~~~json
{
  "online": {
    "kind": "card",
    "amount": 120.0,
    "cardLast4": "1234"
  },
  "counter": {
    "kind": "cash",
    "amount": 50.0,
    "currency": "VND"
  }
}
~~~

Reading:

~~~java
Map<String, Payment> payments = mapper.readValue(
    json,
    new TypeReference<Map<String, Payment>>() {}
);
~~~

The `kind` discriminator lets Jackson pick CardPayment or CashPayment for each value. Declare subtypes explicitly and control allowed types. Avoid enabling broad default typing to read arbitrary class names from untrusted JSON.

## 16. Common Mistakes and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| Value read from Map is LinkedHashMap instead of DTO | Used Map.class or Map<String, Object> | Use TypeReference<Map<String, User>> |
| Casting a value throws ClassCastException | Actual value is not the cast type | Check instanceof or read with an explicit target type |
| Nested Map lacks generic type | Declared raw Map or Object | Declare full TypeReference/JavaType |
| JSON array but target type is Map | Root JSON does not match target type | Use List, array, or Object/JsonNode |
| JSON object but target type is List | Root JSON does not match target type | Use matching DTO or Map |
| Numeric key fails to convert | JSON key is invalid for Java key type | Check data or use a KeyDeserializer |
| Interface value cannot be instantiated | Jackson does not know concrete subtype | Declare subtypes and type metadata |
| Decimal number loses precision | Read into Object as Double | Use BigDecimal or USE_BIG_DECIMAL_FOR_FLOATS |
| Untyped Map read back loses original DTO | JSON lacks concrete type info | Use DTO/generic type or controlled discriminator |

A helpful rule is not to rely on the left-hand variable type and expect Jackson to infer the generic type automatically. The type to instantiate must be passed directly to readValue, readerFor, or convertValue.

## 17. Choosing the Right Data Model

| Need | Suitable Choice |
|---|---|
| Dynamic keys, every value is the same DTO | Map<String, User> |
| Dynamic keys, values are lists of DTOs | Map<String, List<User>> |
| Dynamic keys, each value can have a different kind | Map<String, Object> |
| Root can be object, array, or scalar | Object or JsonNode |
| Need to inspect structure before picking DTO | JsonNode |
| Fixed data contract with domain meaning | DTO or generic wrapper |
| Large data needing sequential reading | ObjectReader and MappingIterator |
| Java key has a custom type | Key serializer/deserializer |

A typed Map fits when the key/value structure is relatively stable while key names are determined by data, such as user codes, product codes, or group names. DTOs fit when properties have fixed names and need to express a clear contract. Untyped Maps fit when structures vary or flexible processing is needed; JsonNode fits when inspecting the JSON tree before deciding types.

## 18. Comprehensive Example: Reading Data with Both Typed and Untyped Maps

Suppose an API returns an object containing users indexed by code and flexible metadata:

~~~json
{
  "users": {
    "U01": {
      "id": 1,
      "name": "Mai"
    },
    "U02": {
      "id": 2,
      "name": "An"
    }
  },
  "metadata": {
    "source": "partner-api",
    "page": 1,
    "labels": ["active", "verified"]
  }
}
~~~

You can use a DTO wrapper to type the users portion while keeping metadata flexible:

~~~java
public class UserDirectory {
    private Map<String, User> users;
    private Map<String, Object> metadata;

    public Map<String, User> getUsers() {
        return users;
    }

    public void setUsers(Map<String, User> users) {
        this.users = users;
    }

    public Map<String, Object> getMetadata() {
        return metadata;
    }

    public void setMetadata(Map<String, Object> metadata) {
        this.metadata = metadata;
    }
}
~~~

Reading data:

~~~java
UserDirectory directory = mapper.readValue(
    json,
    UserDirectory.class
);

User firstUser = directory.getUsers().get("U01");
System.out.println(firstUser.getName());

Object source = directory.getMetadata().get("source");
if (source instanceof String sourceName) {
    System.out.println(sourceName);
}
~~~

Jackson creates the values of users as User because the property type was declared. Values in metadata are read under untyped rules: source becomes String, page becomes an appropriate numeric type, and labels becomes a List.

When writing back:

~~~java
String output = mapper
    .writerWithDefaultPrettyPrinter()
    .writeValueAsString(directory);
~~~

Jackson writes users according to the User structure and writes metadata according to the actual runtime type of each value. This hybrid approach is useful when part of the contract is stable and part of the metadata needs flexibility.

When choosing a target type for Jackson, identify which parts of the JSON already have a clear schema and which parts remain dynamic. Provide concrete types for stable data; use Object or Map<String, Object> only where flexibility is truly needed. This preserves extensibility while still taking advantage of Java's type checking and clarity.
