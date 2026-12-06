# Distinguishing Read Configuration, Write Configuration, and Mapping Configuration

In Jackson, reading JSON, writing JSON, and mapping between JSON and Java properties are three related but non-identical groups of responsibilities. Distinguishing them helps you place each option in the right location, avoid overly broad global configuration, and easily explain why the same ObjectMapper can read data under one rule while writing data under another.

For example, when receiving JSON from an API, an application may want to ignore unknown fields for compatibility with newer API versions. When sending JSON out, the application may want human-readable formatting or to omit properties with null values. Meanwhile, a rule renaming fullName to full_name needs to be applied consistently for both reading and writing. These three needs belong to three different configuration groups.

## 1. Overview of the Three Configuration Groups

| Group | Primary Processing Direction | Question the Configuration Answers | Common APIs |
|---|---|---|---|
| Read configuration (deserialization) | JSON → Java object | How does Jackson process input data and instantiate objects? | DeserializationFeature, ObjectReader, DeserializationConfig |
| Write configuration (serialization) | Java object → JSON | How does Jackson represent output objects as JSON? | SerializationFeature, ObjectWriter, SerializationConfig |
| Mapping configuration (mapping) | Rules linking JSON and Java | Which property corresponds to which property, and how are they discovered and interpreted? | MapperFeature, annotations, naming strategy, visibility, modules |

The processing flow can be visualized as follows:

~~~text
                         MAPPING CONFIGURATION
              property names, annotations, visibility,
              data types, constructors, serializers...
                              │
                              ▼
Input JSON ──► Parser ──► Deserializer ──► Java Object
                  ▲              ▲
                  │              │
          JSON input         Read configuration
          syntax config      (DeserializationFeature)

Java Object ──► Serializer ──► Generator ──► Output JSON
                       ▲              ▲
                       │              │
                 Write config    JSON output
                 (SerializationFeature) syntax config
~~~

The diagram shows that mapping configuration participates in how Jackson determines how to link data with the Java model. Read and write configurations control the behavior of each processing direction. The parser and generator also have low-level options to control JSON syntax.

## 2. Read Configuration: JSON to Java Objects

Read configuration determines how Jackson reacts when converting JSON into Java objects. Commonly used options reside in DeserializationFeature.

Some examples:

| Option | Effect |
|---|---|
| FAIL_ON_UNKNOWN_PROPERTIES | Fails when JSON contains a property not found on the Java class. |
| FAIL_ON_NULL_FOR_PRIMITIVES | Fails when JSON passes null for a primitive type such as int or boolean. |
| ACCEPT_SINGLE_VALUE_AS_ARRAY | Allows a single value to be read as a single-element array or collection. |
| UNWRAP_SINGLE_VALUE_ARRAYS | Allows reading a single-element array as a single value in supported cases. |
| READ_ENUMS_USING_TO_STRING | Uses the enum's toString() when converting a JSON value into an enum. |

For example, a Java class has two properties name and age, but the received JSON includes an extra source field:

~~~java
public class Customer {
    private String name;
    private int age;

    public Customer() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
~~~

~~~json
{
  "name": "Lan",
  "age": 25,
  "source": "mobile-app"
}
~~~

By default, FAIL_ON_UNKNOWN_PROPERTIES is enabled. Because Customer has no source property, the read operation can throw UnrecognizedPropertyException. If the application wants to accept extra fields from the API, it can disable this option:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Customer customer = mapper.readValue(json, Customer.class);
~~~

This is read configuration because it only changes how Jackson handles input data. It does not decide whether output JSON is indented, nor does it rename Java properties.

### Using ObjectReader for a Specific Read

If only one data-ingestion flow needs to ignore unknown properties while other flows must remain strict, you should not mutate the mapper's shared configuration per request. You can create an ObjectReader with its own configuration:

~~~java
ObjectMapper mapper = new ObjectMapper();

ObjectReader strictReader = mapper.readerFor(Customer.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectReader tolerantReader = mapper.readerFor(Customer.class)
    .without(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

Customer strictCustomer = strictReader.readValue(json);
Customer tolerantCustomer = tolerantReader.readValue(json);
~~~

ObjectReader is an immutable read object. Configuration attached to a reader applies to reads performed through that reader without altering the underlying ObjectMapper configuration. This is the right approach when multiple APIs or data sources have different input requirements.

## 3. Write Configuration: Java Objects to JSON

Write configuration determines how Jackson converts Java objects into JSON. Commonly used options reside in SerializationFeature.

Some examples:

| Option | Effect |
|---|---|
| INDENT_OUTPUT | Adds whitespace and newlines so JSON is easier to read. |
| FAIL_ON_EMPTY_BEANS | Fails when Jackson finds no writable properties on a bean. |
| WRAP_ROOT_VALUE | Wraps the root value in a property bearing the root name when a suitable root name is configured. |
| WRITE_ENUMS_USING_TO_STRING | Uses the enum's toString() when writing an enum to JSON. |
| WRITE_DATES_AS_TIMESTAMPS | Controls writing date/time types as timestamps where supported by the corresponding serializer. |

Example enabling pretty formatting:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(SerializationFeature.INDENT_OUTPUT);

String json = mapper.writeValueAsString(customer);
~~~

The result can be formatted across multiple lines with indentation. If INDENT_OUTPUT is disabled, Jackson still writes the same data but uses a more compact JSON form. Property contents do not change simply because indentation is turned on or off.

Another example is omitting null properties when writing:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;

ObjectMapper mapper = new ObjectMapper();
mapper.setSerializationInclusion(JsonInclude.Include.NON_NULL);
~~~

This setting affects output JSON: properties with null values are omitted. It does not mean Jackson will ignore null fields when reading JSON. To control read-time behavior, choose the appropriate read options or mapping rules.

### Using ObjectWriter for a Specific Write

You can create separate writers for each output format:

~~~java
ObjectMapper mapper = new ObjectMapper();

ObjectWriter prettyWriter = mapper.writerFor(Customer.class)
    .with(SerializationFeature.INDENT_OUTPUT);

ObjectWriter compactWriter = mapper.writerFor(Customer.class)
    .without(SerializationFeature.INDENT_OUTPUT);

String prettyJson = prettyWriter.writeValueAsString(customer);
String compactJson = compactWriter.writeValueAsString(customer);
~~~

ObjectWriter is also immutable and reusable. For instance, internal logs can use a readable writer, while API responses use a compact writer. Both still rely on the same Java model and mapping rules of the mapper.

## 4. Mapping Configuration: Linking JSON Properties to the Java Model

Mapping configuration determines how Jackson recognizes Java properties and links them with names, types, and data structures in JSON. This is the rule layer underlying both reading and writing.

Topics typically belonging to this group include:

- **Property discovery:** whether Jackson recognizes fields, getters, setters, or constructors.
- **Property naming:** the JSON name corresponding to a Java property name, and whether a global renaming rule is applied.
- **Annotations:** how @JsonProperty, @JsonAlias, @JsonIgnore, @JsonCreator, @JsonFormat, and other Jackson annotations are interpreted.
- **Visibility:** which fields or accessors are permitted to participate in mapping.
- **Data types and converters:** custom serializers, deserializers, modules, or conversion rules.
- **Mix-ins:** attaching Jackson metadata to a class without modifying that class's source code.

MapperFeature contains many options affecting how Jackson discovers and interprets models. For example:

| Option | Meaning |
|---|---|
| USE_ANNOTATIONS | Allows Jackson to use annotations to determine mapping rules. |
| AUTO_DETECT_FIELDS | Controls automatic field discovery. |
| AUTO_DETECT_GETTERS | Controls automatic getter discovery. |
| AUTO_DETECT_SETTERS | Controls automatic setter discovery. |
| ACCEPT_CASE_INSENSITIVE_PROPERTIES | Allows case-insensitive property name matching when reading properties. |

### Property Renaming Example

Java typically uses camelCase, whereas an API may use snake_case. A naming strategy can be declared so Jackson applies a global naming rule:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

Given the class:

~~~java
public class User {
    private String fullName;

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
~~~

Jackson can map the Java property fullName with the name full_name in JSON:

~~~json
{
  "full_name": "Nguyen Van An"
}
~~~

This naming rule applies in both directions: when reading, Jackson looks for full_name to assign to fullName; when writing, Jackson uses full_name as the JSON property name. Therefore, a naming strategy is a mapping rule, not merely a read configuration or write configuration.

### Using Annotations to Describe Mapping

When a property needs a specific name, @JsonProperty can be used:

~~~java
public class Account {
    @JsonProperty("account_id")
    private Long id;

    // getters and setters
}
~~~

This annotation declares an explicit JSON name for the property. Jackson uses it when reading and writing, unless access settings or another annotation restrict one direction.

Some annotations have their own scope:

- @JsonAlias declares alternative names accepted during deserialization. When writing, Jackson still uses the primary property name.
- @JsonIgnore typically excludes the property from both reading and writing according to annotation rules.
- @JsonProperty(access = JsonProperty.Access.WRITE_ONLY) allows receiving a value when reading while omitting that property when writing.
- @JsonFormat describes formatting for certain data types, such as dates/times or enums; the exact effect depends on that type's serializer or deserializer.

Thus, an annotation may participate in both directions or only one direction. Placing an annotation on a class does not automatically turn all of its behavior into write configuration or read configuration; examine the specific meaning of the annotation.

### Modules and Custom Serializers/Deserializers

A module can register serializers, deserializers, datatype support, or additional introspection rules. For example, JavaTimeModule adds handling for Java Time API date/time types:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();
~~~

If an application's data type has a custom format, custom serializers and deserializers can be registered. The serializer is invoked on the write side; the deserializer is invoked on the read side. However, registering them is part of mapper configuration and the type-mapping mechanism, because Jackson needs to know which converter corresponds to that Java type.

## 5. Distinguishing Databind Configuration from Parser and Generator Configuration

Beyond the three groups above, Jackson also has configuration at the JSON syntax processing layer:

- The parser reads character or byte streams and produces tokens. Options such as JsonReadFeature.ALLOW_JAVA_COMMENTS or JsonReadFeature.ALLOW_TRAILING_COMMA control what input syntax is accepted.
- The generator creates output JSON syntax. Options in JsonWriteFeature control how tokens are written and formatted at the generator layer.

Do not confuse JsonReadFeature with DeserializationFeature. For example, allowing a trailing comma in JSON is a parser decision; ignoring a JSON property that does not exist on the Java class is a databind process decision.

Similarly, JsonWriteFeature is not synonymous with SerializationFeature. The generator decides how JSON syntax is written; the serializer decides how Java objects and properties are represented as JSON values.

They can be distinguished by the question asked:

| Question | Appropriate Configuration Layer |
|---|---|
| Is JSON allowed to contain comments or trailing commas? | Parser, JsonReadFeature |
| Should a JSON field missing from the Java class raise an error? | Read, DeserializationFeature |
| Does Java's fullName correspond to full_name in JSON? | Mapping, naming strategy or annotation |
| Should output JSON be indented? | Write, SerializationFeature.INDENT_OUTPUT |
| Should the generator write field names using a specific syntax rule? | Generator, JsonWriteFeature |

## 6. Combining the Three Groups in One ObjectMapper

In applications, an ObjectMapper often holds shared configuration for a data domain or an integration. A builder can be used to set up rules before use:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
    // Mapping rules
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_PROPERTIES)

    // Read rules
    .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)

    // Write rules
    .enable(SerializationFeature.INDENT_OUTPUT)

    // Data type support
    .addModule(new JavaTimeModule())
    .build();
~~~

In this example:

1. The naming strategy and MapperFeature control how Jackson recognizes property names.
2. FAIL_ON_UNKNOWN_PROPERTIES controls how Jackson handles unknown properties when reading.
3. INDENT_OUTPUT controls how Jackson formats JSON when writing.
4. JavaTimeModule provides conversion support for Java Time date/time types.

Import names and some builder APIs may differ in older Jackson versions. The example above uses modern Jackson Databind 2.x APIs; JsonMapper.builder() has been available since 2.10 and PropertyNamingStrategies in newer 2.x releases.

After creating the mapper, configurations can be separated per operation:

~~~java
ObjectReader customerReader = mapper.readerFor(Customer.class)
    .with(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

ObjectWriter customerApiWriter = mapper.writerFor(Customer.class)
    .without(SerializationFeature.INDENT_OUTPUT);

Customer customer = customerReader.readValue(inputJson);
String outputJson = customerApiWriter.writeValueAsString(customer);
~~~

The mapper still provides the shared naming strategy and modules. The reader adds strict reading requirements for that operation; the writer requests compact JSON for that write operation.

## 7. Choosing the Right Place for Configuration

When you need to add an option, identify which part of the flow it affects:

1. **Affects input JSON data after the parser has produced tokens?** Check DeserializationFeature or ObjectReader.
2. **Affects JSON generated from Java objects?** Check SerializationFeature or ObjectWriter.
3. **Affects how properties are discovered, property names, annotations, visibility, or type converters?** Check MapperFeature, annotations, naming strategies, modules, or custom serializers/deserializers.
4. **Affects raw JSON syntax?** Check parser or generator configuration such as JsonReadFeature and JsonWriteFeature.

Some easily confused situations:

| Requirement | Where to Look for Configuration |
|---|---|
| Ignore a new field added by an API when receiving JSON | DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES |
| Disallow assigning null to an int when reading | DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES |
| Return JSON with newlines and indentation | SerializationFeature.INDENT_OUTPUT |
| Omit properties with null values | JsonInclude or inclusion configuration when writing |
| Rename Java properties to snake_case | PropertyNamingStrategies.SNAKE_CASE |
| Accept a property on input only, do not output it | @JsonProperty(access = WRITE_ONLY) |
| Accept comments in JSON text | JsonReadFeature at the parser layer |
| Define how to read a special business data type | Custom deserializer or module |

Note that an annotation or module can supply rules for multiple directions. Classify by concrete behavior rather than solely by declaration site. For instance, @JsonAlias is name-mapping metadata yet only takes effect when reading; whereas a naming strategy is usually used in both reading and writing.

## 8. Configuration Scope and Reusability

Jackson provides multiple levels to avoid mutating global configuration:

- **Mapper level:** shared default settings, usually created once via JsonMapper.builder() or ObjectMapper and configured before use.
- **Operation level:** create an ObjectReader or ObjectWriter to apply custom rules for a single type or processing flow.
- **Class or property level:** use annotations to describe rules tied to the data model.
- **Parser/generator level:** configure JsonFactory when JSON syntax needs to be adjusted at the stream layer.

ObjectReader and ObjectWriter are immutable, lightweight, and reusable objects. They are well suited for sharing different read/write policies without continuously toggling features on a shared mapper.

ObjectMapper can be used safely across multiple threads once all configuration is complete before threads begin reading or writing. Therefore, create and configure the mapper during application startup and reuse it. Avoid mutating a shared mapper's configuration while handling requests; create a dedicated reader or writer for specific needs.

A useful practical rule is to place stable model rules at the mapper or annotation level, and API-dependent policies at the ObjectReader and ObjectWriter level. This organization clarifies responsibilities, limits unintended side effects, and allows independent control over inputs and outputs.
