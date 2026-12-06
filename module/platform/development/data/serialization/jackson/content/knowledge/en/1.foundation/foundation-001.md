# What Is Jackson and What Data Exchange Problem Does It Solve?

Imagine a Java application with an `Order` object in memory. The application needs to send that order to a web frontend, another Java service, or save it to a file for later processing. The `Order` object is a data structure belonging to the Java program; an application written in JavaScript or Python cannot directly receive an object residing in JVM memory. Both sides need a common data representation that both can read and produce.

That is the data exchange problem. **Jackson** is a library in the Java ecosystem that solves this problem by converting data between Java objects and structured data formats, most commonly JSON.

## 1. Why Do Applications Need to Exchange Data?

A program rarely operates in isolation. It may exchange information with:

- A web frontend or mobile application.
- Another service within the same system.
- A partner's system.
- A message queue or an independently running process.
- Configuration files or data files saved to be read back later.

Each program may use its own language, platform, and way of organizing data. For example, Java represents an order with a class or record; JavaScript might represent the same information with an object. Even though their in-memory storage differs, both sides still need to agree on **which data is sent, what the field names are, and what value type each field carries**.

A Java object is not a suitable exchange format because it is tied to Java's class structure, data types, and runtime environment. Sending the raw memory layout of an object also does not create a stable data contract for another program. Instead, systems typically convert data into a structured, language-independent representation, then transmit that representation over HTTP, write it to a file, or send it through a message broker.

For example, order information can be represented in JSON as follows:

```json
{
  "id": "DH-1001",
  "amount": 129.50,
  "paid": true
}
```

JSON represents data as text with basic value types such as object, array, string, number, boolean, and null. Many languages have libraries to read and produce JSON, so systems can agree on how to exchange data without sharing Java classes.

## 2. What Is Jackson?

Jackson is an open-source suite of libraries for Java used to read, write, and convert structured data. JSON is the format Jackson most commonly encounters in Java applications, especially when building REST APIs.

Points to distinguish:

- **JSON** is a data representation format.
- **Jackson** is a Java library that can read and write JSON, while also supporting ways to work with other structured data through extension components.
- **Java objects** are data represented by the program in memory using classes, records, collections, and other Java types.

Jackson sits between Java objects and the data representation to be exchanged. It saves the program from having to manually concatenate JSON strings or parse character by character to reconstruct objects.

In the Jackson ecosystem, three components are commonly mentioned:

| Component | Main Role |
| --- | --- |
| `jackson-core` | Reads and writes JSON at the token stream level, providing the foundation for JSON processing. |
| `jackson-databind` | Maps JSON data to and from Java objects and provides APIs such as `ObjectMapper`. |
| `jackson-annotations` | Provides annotations to control mapping behavior, such as property names in JSON. |

When starting out, you usually work directly with `ObjectMapper` from `jackson-databind`. The underlying components collaborate to parse JSON, resolve values, and produce the corresponding Java results.

## 3. Two Conversion Directions: Serialization and Deserialization

Data exchange typically requires two directions of conversion.

### Serialization: from Java object to JSON

Serialization is the process of converting in-program data into a representation that can be written or transmitted. With Jackson, a common case is converting a Java object into a JSON string.

For example, the application has an order:

```java
Order order = new Order("DH-1001", new BigDecimal("129.50"), true);
```

Jackson can convert that object into JSON:

```json
{
  "id": "DH-1001",
  "amount": 129.50,
  "paid": true
}
```

After this step, the application can write the JSON string to a file or pass it to an HTTP component to send to a client. The receiver does not need to know which Java class or record the original object was created from.

### Deserialization: from JSON to Java object

Deserialization is the reverse direction: reading the serialized representation, parsing its structure, and creating the corresponding value or object in the program.

For example, the server receives JSON:

```json
{
  "id": "DH-1001",
  "amount": 129.50,
  "paid": true
}
```

Jackson can map the `id`, `amount`, and `paid` fields into an `Order` object. Afterward, Java code can read `order.id()`, `order.amount()`, or `order.paid()` as ordinary Java data.

You can remember these two directions with the following table:

| Conversion Direction | Name | Result |
| --- | --- | --- |
| Java object → JSON | Serialization | JSON-formatted data to write or send |
| JSON → Java object | Deserialization | Java object or value for the program to process |

## 4. Minimal Example with ObjectMapper

`ObjectMapper` is the high-level API commonly used to convert between JSON and Java types. The following example uses a Java record to describe an order:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigDecimal;

record Order(String id, BigDecimal amount, boolean paid) {}

public class JacksonExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        // Data existing as a Java object.
        Order original = new Order(
                "DH-1001",
                new BigDecimal("129.50"),
                true
        );

        // Serialization: Java object -> JSON string.
        String json = mapper.writeValueAsString(original);
        System.out.println(json);

        // Deserialization: JSON string -> Java object.
        Order restored = mapper.readValue(json, Order.class);
        System.out.println(restored.amount());
    }
}
```

In this example:

1. `ObjectMapper` is the object that provides JSON mapping operations.
2. `writeValueAsString(original)` reads data from the object and produces a JSON string.
3. `readValue(json, Order.class)` parses the JSON and creates an `Order`.
4. `Order.class` tells Jackson the Java type into which the result should be mapped.

The example focuses on the conversion concept. In real projects, classes or records used to receive and return data are usually designed as DTOs (Data Transfer Objects) aligned with the system's API contract.

## 5. How Does Jackson Participate in Data Exchange?

In an API, data typically passes through a flow like this:

```text
Client
  │
  │ sends JSON in HTTP request
  ▼
HTTP message converter + Jackson
  │
  │ deserialization
  ▼
Java DTO
  │
  │ business processing
  ▼
Java DTO or return result
  │
  │ serialization
  ▼
HTTP message converter + Jackson
  │
  │ JSON in HTTP response
  ▼
Client
```

When a client sends a request, Jackson helps convert the JSON portion of the request into a Java type that the controller or processing layer can use. When the server returns a result, Jackson helps convert the Java object into JSON in the response.

With Spring Boot Web, when the appropriate dependencies are present, the framework usually integrates Jackson via HTTP message converters. As a result, a controller can accept a DTO as a parameter and return an object; Spring MVC works with the converter to read or write JSON. Jackson handles data mapping, while Spring MVC manages the HTTP processing flow and invokes the controller.

This also shows that Jackson is neither a REST API nor the HTTP protocol. HTTP governs how requests and responses are transmitted; REST is an API design style; JSON is a data format; Jackson is a Java library that helps read and write that format.

## 6. What Types of Data Can Jackson Map?

With its data-binding mechanism, Jackson can work with many common structures:

- **Simple types:** `String`, numbers, `boolean`, and their corresponding types.
- **Objects:** classes or records with properties.
- **Nested objects:** an object containing another object.
- **Collections:** `List`, arrays, and compatible collection structures.
- **Maps:** key-value pair data.
- **Enums:** values defined in an enumerated type.
- **JSON trees:** using `JsonNode` when you want to read or manipulate a JSON structure without immediately mapping it to a specific class.

Jackson also has modules to support additional data types or formats. For instance, a project can add the appropriate module when it needs to handle Java Time date/time types. Specific mapping capabilities depend on the version, modules, and configuration in use.

## 7. What Does Jackson Solve and What Does It Not Solve?

Jackson focuses on reading, writing, and mapping data structures. It does not determine the business meaning of the data on its own.

For example, Jackson can read the `amount` field as a `BigDecimal`, but whether that amount is valid for the order or whether the user is authorized to pay belongs to validation and business logic. Similarly, Jackson can produce JSON, but it does not send HTTP requests, authenticate callers, encrypt connections, or guarantee message delivery to the destination system.

When designing exchanged data, the application still needs to agree on rules such as:

- Field names in JSON and the value type of each field.
- Which fields are required and which may be absent or `null`.
- How dates/times, decimal numbers, and enum values are represented.
- How new or deprecated fields are handled when the two sides are deployed at different times.
- Which fields are allowed to be exposed externally.

In particular, do not assume every field in an internal entity is suitable to expose directly in an API. DTOs help clearly define which data belongs to the exchange contract, avoiding accidental exposure of internal information or tightly coupling the API to the storage model.

If JSON does not match the expected Java type, mapping may fail. For example, a field expected to be a number is sent as a string that cannot be converted. In that case, the application needs to handle the input error appropriately; Jackson cannot accurately guess business intent on the program's behalf.

## 8. When Should You Think of Jackson?

Jackson is useful when a Java application needs to:

1. Receive JSON from a REST API and convert it into a DTO for processing.
2. Convert Java results into JSON to return to a client.
3. Read or write JSON data in files.
4. Send and receive JSON payloads through messaging systems or integrate with other services.
5. Flexibly parse JSON using a data tree when the input structure is not completely fixed.

In these situations, Jackson handles the conversion between external data representations and the data types used by the Java program. This allows business code to work with Java objects rather than manually processing JSON strings everywhere.

## Key Takeaways

Jackson is a data-processing library suite for Java, most commonly used to work with JSON. It solves the need to convert data between Java objects and a structured representation that other applications or languages can exchange.

- Java object to JSON is **serialization**.
- JSON to Java object is **deserialization**.
- `ObjectMapper` is the common high-level API for performing both conversion directions.
- Jackson handles reading, writing, and mapping data; API contracts, validation, business logic, and transport belong to other parts of the application's responsibilities.
