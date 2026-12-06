# Reading and Writing Simple POJOs with Basic Properties

Jackson converts data between Java objects and JSON. With a simple POJO, an application can serialize an object into JSON or deserialize JSON into a Java object using `ObjectMapper` methods. This is the foundational operation before working with collections, nested objects, generic types, and custom serializers.

A POJO (Plain Old Java Object) is a regular Java class used to represent data. The class typically has fields, constructors, getters, and setters. Jackson relies on the class structure, property detection rules, and mapper configuration to decide which data is written to JSON or assigned to the object when reading JSON.

## 1. Conversion flow

The two main operations convert in opposite directions:

- **Serialization**: converts a Java object into JSON.
- **Deserialization**: reads JSON and constructs a Java object.

~~~mermaid
flowchart LR
    A[POJO in Java] -->|writeValueAsString / writeValue| B[JSON]
    B -->|readValue| C[New POJO]
~~~

For example, a Java object with id, name, and age can be written as:

~~~json
{
  "id": "CUS-001",
  "name": "An",
  "age": 25
}
~~~

When reading JSON, Jackson needs to know the target Java type. JSON does not inherently carry information stating that it must become a Customer class. The application provides the target type in the readValue call.

The central API of Jackson Databind is **ObjectMapper**:

~~~java
ObjectMapper mapper = new ObjectMapper();

String json = mapper.writeValueAsString(customer);
Customer restored = mapper.readValue(json, Customer.class);
~~~

## 2. Preparing a simple POJO

### 2.1. Fields and properties

A field is a member variable storing an object's state. A property is an attribute that Jackson detects through fields, getters, setters, constructors, or annotations according to introspection and visibility rules.

A simple JavaBean typically has fields, a no-argument constructor, getters, and setters:

~~~java
public class Customer {

    private String id;
    private String name;
    private int age;
    private boolean active;

    public Customer() {
    }

    public Customer(String id, String name, int age, boolean active) {
        this.id = id;
        this.name = name;
        this.age = age;
        this.active = active;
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

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
~~~

Getter and setter names follow the JavaBean convention:

| Property | Getter | Setter |
|---|---|---|
| id | getId() | setId(String id) |
| name | getName() | setName(String name) |
| age | getAge() | setAge(int age) |
| active | isActive() | setActive(boolean active) |

For primitive boolean, the getter typically uses the `is` prefix. For other types, the getter typically uses `get`. The setter typically uses `set` and takes one parameter.

The fields in the example are private. Jackson can still detect properties through public getters and setters. There is no need to make all fields public just to serialize or deserialize.

### 2.2. No-argument constructor

For a typical JavaBean, the deserialization process can be visualized as follows:

1. Jackson instantiates the object using the no-argument constructor.
2. Jackson parses the keys and values in the JSON.
3. Jackson looks up the corresponding Java property.
4. Jackson converts the JSON value into the appropriate Java type.
5. Jackson invokes the setter or assigns the field according to configuration.

Therefore, a no-argument constructor and setters are a common way for Jackson to instantiate POJOs. If a class only has a parameterized constructor, no setters, and no suitable creator, Jackson may not know how to instantiate the object.

Not every Java type is required to have a no-argument constructor. Jackson also supports designated constructors/factory methods, immutable classes, and records. However, a JavaBean with a no-argument constructor is the easiest way to learn when starting out.

### 2.3. Fields do not always automatically become JSON properties

Jackson detects properties based on visibility configuration and metadata. In typical usage:

- A public getter can cause a property to appear in JSON during serialization.
- A public setter can be used to assign a property during deserialization.
- A field can be detected directly depending on visibility and configuration.
- Annotations can rename, ignore, or adjust how a property is handled.

A private field without a getter may not be written to JSON under typical default configuration. If you need to use that field as a property, you can add a getter or appropriate configuration/annotations.

## 3. Serialization: writing a POJO to JSON

### 3.1. Writing to a JSON string

When data is in memory and a JSON string is needed, use **writeValueAsString**:

~~~java
ObjectMapper mapper = new ObjectMapper();

Customer customer = new Customer(
        "CUS-001",
        "An",
        25,
        true
);

String json = mapper.writeValueAsString(customer);
System.out.println(json);
~~~

The output looks like:

~~~json
{"id":"CUS-001","name":"An","age":25,"active":true}
~~~

Property order in the output should not be treated as a default contract if the application has not explicitly specified it. JSON objects are processed by key name. If a stable order is needed for a specific requirement, you can use annotations or property-ordering configuration.

When calling writeValueAsString, Jackson determines the runtime type, finds serializable properties, reads values from getters or detected fields, converts each value to JSON, and builds the resulting string.

### 3.2. Writing indented JSON

Compact JSON is suitable for transmission. When debugging or saving files for human reading, you can produce formatted output:

~~~java
String prettyJson = mapper
        .writerWithDefaultPrettyPrinter()
        .writeValueAsString(customer);

System.out.println(prettyJson);
~~~

Example output:

~~~json
{
  "id" : "CUS-001",
  "name" : "An",
  "age" : 25,
  "active" : true
}
~~~

The pretty printer only changes how JSON is formatted, without altering the meaning of the data.

### 3.3. Writing an object to a file

If you need to save JSON to a file, use the writeValue overload taking a File or OutputStream:

~~~java
Path path = Path.of("data", "customer.json");

try {
    Files.createDirectories(path.getParent());
    mapper.writeValue(path.toFile(), customer);
} catch (IOException e) {
    throw new UncheckedIOException("Cannot write customer JSON", e);
}
~~~

Jackson generates JSON and writes the data to the file. When writing files, handle I/O errors such as invalid paths, missing permissions, or storage device failures.

If opening an OutputStream yourself, use try-with-resources to close the resource:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    mapper.writeValue(output, customer);
}
~~~

### 3.4. Null values during serialization

Under the common default policy of Jackson Databind, properties with null values can still be written to JSON:

~~~json
{
  "name": "An",
  "email": null
}
~~~

If you want to omit null properties, you can add an annotation:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class Customer {
    private String name;
    private String email;

    // Constructor, getters, and setters.
}
~~~

This annotation instructs Jackson to include only properties with non-null values in JSON according to the chosen condition. Inclusion policies can also be set at the mapper level. Annotations have model/property scope, whereas mapper configuration can affect multiple models.

## 4. Deserialization: reading JSON into a POJO

### 4.1. Reading from a JSON string

Use **readValue** and pass the target Java type:

~~~java
String json = """
        {
          "id": "CUS-001",
          "name": "An",
          "age": 25,
          "active": true
        }
        """;

ObjectMapper mapper = new ObjectMapper();

Customer customer = mapper.readValue(json, Customer.class);

System.out.println(customer.getId());
System.out.println(customer.getName());
System.out.println(customer.getAge());
System.out.println(customer.isActive());
~~~

With the JavaBean from the previous section, Jackson instantiates Customer via the no-argument constructor, finds properties matching the JSON keys, converts values, and calls setters or assigns fields according to configuration. Finally, readValue returns the constructed object.

### 4.2. Reading from a file or stream

You can pass a File directly:

~~~java
Path path = Path.of("data", "customer.json");

try {
    Customer customer = mapper.readValue(path.toFile(), Customer.class);
    System.out.println(customer.getName());
} catch (IOException e) {
    throw new UncheckedIOException("Cannot read customer JSON", e);
}
~~~

Or open an InputStream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Customer customer = mapper.readValue(input, Customer.class);
}
~~~

For large data or data arriving over the network, passing a stream directly can avoid holding the entire JSON string in memory. The stream is a byte source; Jackson handles parsing JSON and mapping it into objects.

### 4.3. Renaming properties with annotations

Jackson maps JSON property names to the Java properties it detects. If the names do not match, you can specify the JSON name using **@JsonProperty**:

~~~java
public class Customer {

    @JsonProperty("customer_name")
    private String name;

    public Customer() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
~~~

The JSON then uses the key `customer_name`, while Java code still accesses the property via `name`:

~~~json
{
  "customer_name": "An"
}
~~~

Annotations help decouple names in the JSON contract from internal names in Java.

## 5. Mapping basic properties

### 5.1. String

A JSON string is mapped to `String`:

~~~java
private String name;
~~~

~~~json
{
  "name": "An"
}
~~~

`String` is suitable for names, identifiers, descriptions, and text data. JSON strings must use double quotes; numbers written inside double quotes are still strings, not JSON numbers.

### 5.2. Integers

Commonly used Java types include `int`, `Integer`, `long`, and `Long`:

~~~java
private int age;
private Integer rewardPoints;
private long totalViews;
~~~

Corresponding JSON numbers:

~~~json
{
  "age": 25,
  "rewardPoints": 120,
  "totalViews": 9000000
}
~~~

Choose the type based on value range and business meaning. `int` and `long` are primitives; `Integer` and `Long` are wrapper objects and can hold `null`.

### 5.3. Decimal numbers

You can use `double` for ordinary floating-point data. For decimal numbers requiring exact precision, such as monetary values, consider `BigDecimal`:

~~~java
private BigDecimal unitPrice;
~~~

~~~json
{
  "unitPrice": 125000.50
}
~~~

JSON does not specify whether this value should become a `double` or a `BigDecimal`. The Java field's type determines the target type Jackson uses. `BigDecimal` avoids binary representation errors common with `float`/`double`, though the application must still define scale and rounding rules according to business logic.

### 5.4. Boolean

JSON booleans use `true` or `false`, without double quotes:

~~~java
private boolean active;
private Boolean verified;
~~~

~~~json
{
  "active": true,
  "verified": false
}
~~~

With primitive `boolean`, the JavaBean getter typically takes the form `isActive()`. With the `Boolean` wrapper, a `getVerified()` getter can be used. The `Boolean` wrapper can also represent an unknown state using `null`.

### 5.5. Basic enums

Enums are used to represent a finite set of values:

~~~java
public enum AccountStatus {
    ACTIVE,
    LOCKED,
    CLOSED
}
~~~

~~~java
private AccountStatus status;
~~~

JSON typically represents an enum as a string matching the constant name:

~~~json
{
  "status": "ACTIVE"
}
~~~

If JSON sends a value that does not match the enum, Jackson may report an error depending on configuration. If an external contract uses codes different from the Java constant names, declare explicit mapping rules instead of relying on renaming enum constants in source code.

## 6. Distinguishing absent properties, null, and default values

This is an important point when reading JSON into a POJO.

### 6.1. Absent property

JSON:

~~~json
{
  "name": "An"
}
~~~

Class:

~~~java
public class Customer {
    private String name;
    private int age;

    // Constructor, getters, and setters.
}
~~~

If JSON does not contain `age`, Jackson has no new value to assign to that property. On a newly created object from the no-argument constructor, `age` usually retains Java's default value of `0`.

If the constructor actively assigns an initial value, that value can be retained when JSON does not contain the corresponding property:

~~~java
public Customer() {
    this.age = 18;
}
~~~

### 6.2. Property with null value

JSON:

~~~json
{
  "name": "An",
  "age": null
}
~~~

With reference fields like `String` or `Integer`, `null` can be assigned to the field depending on configuration and setter behavior. With primitives like `int`, Java has no `null` value. How Jackson handles `null` for primitives depends on features/configuration; typical defaults may convert it to the default value, whereas enabling `FAIL_ON_NULL_FOR_PRIMITIVES` causes reading to fail.

If an attribute can lack a value, a wrapper usually expresses that more accurately:

~~~java
private Integer age;
~~~

### 6.3. Empty string and number 0

The following JSON payloads carry different meanings:

~~~json
{
  "name": ""
}
~~~

~~~json
{
  "age": 0
}
~~~

An empty string is a string value of length 0; the number 0 is a number value. Both differ from a missing property or a property with a null value.

| JSON state | Meaning | Common Java example |
|---|---|---|
| Key absent | Property not sent | Field retains current/default value |
| Key with null value | Null value sent | Reference can receive null |
| Empty string | Zero-character string sent | Empty string |
| Number 0 | Zero number sent | `0`, `0L`, `BigDecimal.ZERO` |
| Boolean false | False value sent | `false` |

When building an update API, define the meaning of each state. Avoid using a primitive if business logic needs to distinguish "not sent" from "sent value 0".

## 7. Cases where JSON does not match the POJO

### 7.1. JSON contains a property that does not exist in the class

If the `Customer` class has no `department` property yet JSON sends `department`, a directly created Jackson Databind mapper under standard configuration may throw an unknown-property error. You can add the property, use `@JsonIgnoreProperties(ignoreUnknown = true)`, or configure `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES` according to application policy.

You should not automatically ignore all unknown properties in every API. For some contracts, rejecting out-of-schema data helps catch client bugs.

### 7.2. JSON has an incompatible data type

If a Java field is declared as `int` yet JSON sends an object or an unconvertible string, Jackson may throw a mapping error. Fix the input data or the Java model according to the agreed contract. Do not catch the exception and assign an arbitrary value to mask bad data.

### 7.3. Property name mismatch

If JSON uses `customer_name` while the class has property `customerName`, the mapper needs a matching naming strategy or annotation. You can use `@JsonProperty` on the property or set a global naming strategy on the mapper when the entire JSON contract follows the same rule.

### 7.4. Non-standard getter or setter

Methods with wrong names or wrong signatures may not be recognized by Jackson as the intended property. When a field is not serialized or not populated, inspect getters, setters, visibility, annotations, and the naming strategy on the mapper.

## 8. Complete example: writing and reading back a POJO

The example below can be placed in a Java project with the Jackson Databind dependency added:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class CustomerJsonDemo {

    public static class Customer {
        private String id;
        private String name;
        private int age;
        private boolean active;

        public Customer() {
        }

        public Customer(String id, String name, int age, boolean active) {
            this.id = id;
            this.name = name;
            this.age = age;
            this.active = active;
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

        public int getAge() {
            return age;
        }

        public void setAge(int age) {
            this.age = age;
        }

        public boolean isActive() {
            return active;
        }

        public void setActive(boolean active) {
            this.active = active;
        }
    }

    public static void main(String[] args) throws IOException {
        ObjectMapper mapper = new ObjectMapper();

        Customer original = new Customer(
                "CUS-001",
                "An",
                25,
                true
        );

        // Serialization: POJO -> JSON string.
        String json = mapper
                .writerWithDefaultPrettyPrinter()
                .writeValueAsString(original);

        System.out.println("JSON:");
        System.out.println(json);

        // Deserialization: JSON string -> new POJO.
        Customer restored = mapper.readValue(json, Customer.class);

        System.out.println("Restored customer:");
        System.out.println(restored.getId());
        System.out.println(restored.getName());
        System.out.println(restored.getAge());
        System.out.println(restored.isActive());

        // Write JSON to file.
        Path file = Path.of("customer.json");
        Files.writeString(file, json);

        // Read JSON from file into POJO.
        Customer fromFile = mapper.readValue(
                file.toFile(),
                Customer.class
        );

        System.out.println("Read from file: " + fromFile.getName());
    }
}
~~~

The process consists of four operations: creating a Customer object, writing the object to a JSON string, reading JSON into a new object, and then writing and reading back a file. The object after reading is a new instance; it holds matching data, but is not the same reference as the original object.

### 8.1. Verifying with a unit test

~~~java
@Test
void serializesAndDeserializesCustomer() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Customer original = new Customer(
            "CUS-001",
            "An",
            25,
            true
    );

    String json = mapper.writeValueAsString(original);
    Customer restored = mapper.readValue(json, Customer.class);

    assertEquals(original.getId(), restored.getId());
    assertEquals(original.getName(), restored.getName());
    assertEquals(original.getAge(), restored.getAge());
    assertEquals(original.isActive(), restored.isActive());
}
~~~

The test verifies that basic properties are preserved across a serialize/deserialize round trip. When the class gains additional properties, add corresponding assertions or use equality appropriate to the model.

## 9. Notes when using ObjectMapper

### 9.1. Configure before sharing

Typically, an application should create and configure `ObjectMapper` once and reuse it. Finish registering modules and features before sharing the mapper across multiple threads. Avoid changing mapper configuration while serialization/deserialization operations are in progress.

In Spring Boot, inject the framework-managed mapper if you want to share the application's JSON policy. If creating a separate mapper yourself, explicitly register the necessary modules and configuration.

### 9.2. Do not concatenate JSON strings manually

You should not build JSON by string concatenation:

~~~java
String json = "{\"name\":\"" + customer.getName() + "\"}";
~~~

If the name contains double quotes, backslashes, or newline characters, the string may no longer be valid JSON. Let Jackson handle escaping and type conversion:

~~~java
String json = mapper.writeValueAsString(customer);
~~~

### 9.3. Handle exceptions with context

Read/write operations can fail due to invalid JSON syntax, incompatible data, missing files, or permission errors. Preserve the original exception cause and add appropriate context:

~~~java
try {
    Customer customer = mapper.readValue(json, Customer.class);
} catch (JsonProcessingException e) {
    throw new IllegalArgumentException("Customer JSON is invalid", e);
}
~~~

For file operations, also handle `IOException`. Do not catch and ignore exceptions, because execution may continue with an improperly constructed object.

### 9.4. Choose the right Java type for the data

| Data | Suitable Java type |
|---|---|
| Text, identifiers | `String` |
| Integers within `int` range | `int` or `Integer` |
| Larger integers | `long` or `Long` |
| Mandatory boolean value | `boolean` |
| Potentially unknown boolean value | `Boolean` |
| Decimal numbers requiring precision | `BigDecimal` |
| Finite set of values | `enum` |

The Java type is part of the data contract. Choosing the right type helps Jackson map cleanly and reduces the need for casting or exception handling after reading.

## 10. Practice workflow

When working with a basic POJO:

1. Identify the properties to exchange and the Java type of each property.
2. Create a class with fields, constructors, and getters/setters following convention.
3. Create or obtain a configured `ObjectMapper`.
4. Use `writeValueAsString` to serialize the object into a JSON string.
5. Use `readValue` and pass the right target class to read JSON.
6. Verify property names and data types in the JSON.
7. Test cases with missing, null, empty properties and incompatible types.
8. When files are needed, use `writeValue`/`readValue` with `File` or streams and manage resources.
9. Write tests to confirm important data is preserved across serialize/deserialize round trips.

Once you master reading and writing POJOs with `String`, numbers, `boolean`, and `enum`, you can move on to nested objects, collections, generic types, advanced annotations, custom serializers, and custom deserializers.
