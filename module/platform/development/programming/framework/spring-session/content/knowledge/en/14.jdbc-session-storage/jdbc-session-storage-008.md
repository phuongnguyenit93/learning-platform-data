# Binary Attribute Data and Value Conversion

Spring Session JDBC stores session metadata in the `SPRING_SESSION` table and stores each session attribute in the `SPRING_SESSION_ATTRIBUTES` table. The `ATTRIBUTE_BYTES` column holds the binary representation of the attribute value. When an application calls `HttpSession.setAttribute()`, Spring Session must convert the Java object into a `byte[]` before writing to the database; when reading a session, the repository converts those bytes back into a Java object.

This conversion process directly affects the ability to restore a session after a request routes to another instance or after an application upgrade. If instances use different serializers, incompatible classes, or binary data that can no longer be decoded, users can hit errors when reading sessions. Therefore, you need to understand the storage format, `ConversionService`, the default serializer, and how to change formats in a controlled way.

## 1. Session Metadata and the Attributes Table

With Spring Session's default JDBC schema, data is split into two groups:

- `SPRING_SESSION` contains metadata such as `PRIMARY_ID`, `SESSION_ID`, `CREATION_TIME`, `LAST_ACCESS_TIME`, `MAX_INACTIVE_INTERVAL`, `EXPIRY_TIME`, and potentially `PRINCIPAL_NAME` depending on schema.
- `SPRING_SESSION_ATTRIBUTES` contains individual attributes, typically consisting of `SESSION_PRIMARY_ID`, `ATTRIBUTE_NAME`, and `ATTRIBUTE_BYTES`.

Illustrative logical structure example:

| SESSION_PRIMARY_ID | ATTRIBUTE_NAME | ATTRIBUTE_BYTES |
|---|---|---|
| Internal ID of the session record | `cartSnapshot` | Byte array of the cart object |
| Internal ID of the session record | `SPRING_SECURITY_CONTEXT` | Byte array of SecurityContext |
| Internal ID of the session record | `preferredLocale` | Byte array of Locale or equivalent type |

`SESSION_PRIMARY_ID` links the attribute to the session metadata record. It is not the cookie session ID sent by the browser. `ATTRIBUTE_NAME` identifies the attribute name; `ATTRIBUTE_BYTES` holds the serialized payload. Specific SQL schemas can vary by database and Spring Session version. The binary column may be declared as `BLOB`, `BYTEA`, `VARBINARY`, or an equivalent type provided by the schema dialect.

Separating metadata from payload allows the repository to query expiration, principal, or session lists without deserializing all attributes. At the same time, each attribute can be saved/updated individually according to the repository mechanism. However, the payload still depends on the serializer and classes used by the application.

## 2. Conversion Path from Object to byte[]

When an application puts a value into a session, the repository must convert that value into binary data to write into `ATTRIBUTE_BYTES`. When loading the session, the process is reversed.

```mermaid
sequenceDiagram
    participant App as Controller / Spring Security
    participant Session as HttpSession
    participant Repo as JdbcIndexedSessionRepository
    participant Conv as ConversionService
    participant DB as Database

    App->>Session: setAttribute(name, object)
    Session->>Repo: Save attribute change
    Repo->>Conv: convert(object, byte[].class)
    Conv-->>Repo: ATTRIBUTE_BYTES
    Repo->>DB: INSERT/UPDATE SPRING_SESSION_ATTRIBUTES
    DB-->>Repo: Success

    Note over DB,Conv: Subsequent request reads the same session
    Repo->>DB: SELECT ATTRIBUTE_BYTES
    DB-->>Repo: byte[]
    Repo->>Conv: convert(bytes, Object.class)
    Conv-->>Repo: Restored object
    Repo-->>Session: Provide attribute
```

`JdbcIndexedSessionRepository` uses `ConversionService` to convert between attribute objects and `byte[]`. Spring Session JDBC's default configuration uses Java serialization. Applications can supply a custom `ConversionService` to use another format, but converters must support both directions and handle every actual attribute type the application stores.

## 3. Default Serialization Mechanism

In the default configuration, Spring Session JDBC uses Java serialization-based converters to convert objects into byte arrays and restore objects from byte arrays. Consequently, stored values must satisfy Java serialization requirements.

Example of a simple attribute:

```java
import java.io.Serializable;

public final class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSnapshot(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
```

The object can be placed into the session:

```java
HttpSession session = request.getSession();
session.setAttribute("cartSnapshot", new CartSnapshot("CART-42", 3));
```

With Java serialization, the object and the entire object graph it references must be serializable. If a field references a class that does not implement `Serializable`, serialization can fail with `NotSerializableException`. Having the outermost class implement `Serializable` does not guarantee every nested object is valid.

`serialVersionUID` identifies the serialized class version. Declaring a stable value helps control compatibility when the class changes. If omitted, Java computes a default UID based on class structure; changing the class can change the UID and render old data unreadable. However, keeping the same UID does not guarantee every field change is business-compatible. You must test with data written by the previous application version.

## 4. What Should Not Be Stored in a Session

Session attributes are serialized and kept across multiple requests. Store small, stable data required to continue request processing. Avoid storing:

- `HttpServletRequest`, `HttpServletResponse`, `ServletContext`, or objects tied to the request lifecycle.
- JDBC `Connection`, Hibernate `Session`, `EntityManager`, transactions, or repository/service beans.
- Sockets, streams, file handles, threads, executors, or open resources.
- JPA entities with lazy proxies, bidirectional relationships, or large object graphs.
- Objects containing caches, shared mutable state, or frequently changing data.
- Raw passwords, secrets, access tokens, or credentials without a clear need and explicit controls.

Instead of storing a large entity, usually store only `userId`, `cartId`, locale, or a small snapshot DTO. When fresh business data is needed, use the ID to query the business database. This reduces BLOB size, reduces compatibility errors, and avoids storing stale copies of data.

## 5. Common Errors with Java Serialization

| Error/symptom | Possible cause | Resolution |
|---|---|---|
| `NotSerializableException` | An object or field in the object graph does not implement `Serializable` | Replace with a serializable DTO or exclude unnecessary fields |
| `InvalidClassException` | `serialVersionUID` mismatch or incompatible class structure | Identify data version, test migration, or plan forced re-sessioning |
| `ClassNotFoundException` | Reading instance lacks a class used by the writing instance | Synchronize classpath and deploy compatible artifacts across nodes |
| `StreamCorruptedException` | Byte payload is not valid Java serialization or was partially written/corrupted | Check writer serializer, schema migrations, and data integrity |
| `EOFException` | Payload incomplete or truncated | Check write errors, binary column type, and data transport |
| Session readable on one node but errors on another | Instances run different class versions or class loaders | Synchronize artifacts, verify rolling deployment, and run cross-read tests |

Do not handle errors by catching all exceptions and returning `null` for attributes. That can silently lose data and mask security or business bugs. Log the exception type, allowed attribute name, and correlation ID; never log raw byte arrays or full objects.

## 6. ConversionService in Spring Session JDBC

`ConversionService` is Spring's abstraction for converting between types. Spring Session JDBC uses it to convert attributes between `Object` and `byte[]`. This creates an extension point for applications to select an appropriate serialization format.

In Spring Session JDBC configurations that support custom beans, a bean named `springSessionConversionService` is used as the repository's conversion service. A Java serialization-based converter configuration can look like:

```java
import org.springframework.core.convert.ConversionService;
import org.springframework.core.convert.support.GenericConversionService;
import org.springframework.core.serializer.support.DeserializingConverter;
import org.springframework.core.serializer.support.SerializingConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcSessionConversionConfiguration {

    @Bean(name = "springSessionConversionService")
    ConversionService springSessionConversionService() {
        GenericConversionService conversionService =
                new GenericConversionService();
        conversionService.addConverter(
                Object.class, byte[].class, new SerializingConverter());
        conversionService.addConverter(
                byte[].class, Object.class, new DeserializingConverter());
        return conversionService;
    }
}
```

The snippet above illustrates a Java serialization converter pair. In a real application, confirm the exact bean name and auto-configuration mechanism of your Spring Session version. If Spring Boot or the JDBC configuration already creates a default conversion service, replace the bean using the supported mechanism instead of creating competing conversion services.

A custom conversion service must support both directions:

- `Object` to `byte[]` when writing attributes.
- `byte[]` to `Object` when reading attributes.

If only the write converter is registered, subsequent requests will fail to restore the session. If the read direction returns a different type than application code expects, errors may only surface when a request calls `getAttribute()` and casts it.

## 7. Using JSON Instead of Java Serialization

Some applications prefer payloads that are easy to inspect in development, cross-language compatible, or backed by an explicit schema. In that case, Jackson can convert DTOs to JSON and encode JSON into `byte[]` stored in the binary column.

JSON does not solve Java type restoration automatically. If the repository requires converting `byte[]` to `Object`, the converter must know the target type. Do not store arbitrary class names in the payload and let Jackson instantiate arbitrary classes. A safer approach is using application-managed stable type IDs mapped to an allowlist of classes.

The example below illustrates converters for allowlisted session DTOs:

```java
import java.io.IOException;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.core.convert.converter.Converter;

final class SessionAttributeToBytes implements Converter<Object, byte[]> {

    private final ObjectMapper mapper;
    private final Map<Class<?>, String> typeIds;

    SessionAttributeToBytes(ObjectMapper mapper,
            Map<Class<?>, String> typeIds) {
        this.mapper = mapper;
        this.typeIds = typeIds;
    }

    @Override
    public byte[] convert(Object source) {
        String typeId = typeIds.get(source.getClass());
        if (typeId == null) {
            throw new IllegalArgumentException(
                    "Unsupported session attribute type: "
                            + source.getClass().getName());
        }

        ObjectNode envelope = mapper.createObjectNode();
        envelope.put("type", typeId);
        envelope.set("value", mapper.valueToTree(source));
        try {
            return mapper.writeValueAsBytes(envelope);
        } catch (IOException ex) {
            throw new IllegalArgumentException(
                    "Cannot serialize session attribute", ex);
        }
    }
}

final class SessionAttributeFromBytes implements Converter<byte[], Object> {

    private final ObjectMapper mapper;
    private final Map<String, Class<?>> allowedTypes;

    SessionAttributeFromBytes(ObjectMapper mapper,
            Map<String, Class<?>> allowedTypes) {
        this.mapper = mapper;
        this.allowedTypes = allowedTypes;
    }

    @Override
    public Object convert(byte[] source) {
        try {
            JsonNode envelope = mapper.readTree(source);
            String typeId = envelope.path("type").asText();
            Class<?> targetType = allowedTypes.get(typeId);
            if (targetType == null) {
                throw new IllegalArgumentException(
                        "Unknown session attribute type id: " + typeId);
            }
            return mapper.treeToValue(envelope.path("value"), targetType);
        } catch (IOException ex) {
            throw new IllegalArgumentException(
                    "Cannot deserialize session attribute", ex);
        }
    }
}
```

Registering converters with `GenericConversionService`:

```java
@Bean(name = "springSessionConversionService")
ConversionService springSessionConversionService(ObjectMapper objectMapper) {
    Map<Class<?>, String> writeTypes = Map.of(
            CartSnapshot.class, "cart-snapshot-v1");
    Map<String, Class<?>> readTypes = Map.of(
            "cart-snapshot-v1", CartSnapshot.class);

    GenericConversionService conversionService =
            new GenericConversionService();
    conversionService.addConverter(
            new SessionAttributeToBytes(objectMapper, writeTypes));
    conversionService.addConverter(
            new SessionAttributeFromBytes(objectMapper, readTypes));
    return conversionService;
}
```

This is an illustrative example for a controlled set of attribute DTOs. If the application also stores `SecurityContext`, principal, locale, or other framework types, add corresponding serializers/deserializers and type IDs matching your Spring Security/Jackson versions. Do not use this converter verbatim if it does not cover every session type your application actually stores.

In production, use a dedicated `ObjectMapper` explicitly configured for session attributes, with required modules registered and broad polymorphic typing disabled. The type ID in the envelope is an application-managed identifier, not an arbitrary class name supplied by the payload.

## 8. Payload Versioning and Schema Compatibility

When attribute formats change, old data may remain in the JDBC table until sessions expire or are deleted. Therefore, a new converter may need to read payloads written by an older version.

A JSON envelope can include a version:

```json
{
  "type": "cart-snapshot",
  "version": 2,
  "value": {
    "cartId": "CART-42",
    "itemCount": 3,
    "currency": "VND"
  }
}
```

On read, the converter checks `type` and `version`, then selects the corresponding DTO or migration function. For example, version 1 may lack the `currency` field; the converter can assign a business-approved default value. Do not guess default values if they affect currency, access permissions, or business state.

Common strategies:

- Maintain a backward-compatible deserializer for as long as old sessions remain valid.
- Use versioned DTOs and transform each version into the current model.
- Bound session lifetimes to shorten the window requiring old format support.
- Perform controlled data migration if a broad payload change is needed.
- Proactively invalidate sessions during a deployment if compatibility cannot be guaranteed, while preparing a re-login flow.

Do not swap the serializer on one instance while other instances still read/write the same table using an incompatible format. In rolling deployments, any node can receive a given user's requests; serializers must remain compatible throughout the transition window.

## 9. Payload Size and JDBC Performance

Each session attribute can create a row in `SPRING_SESSION_ATTRIBUTES`. A session containing many large attributes increases:

- Database size and backup cost.
- Bytes transferred over JDBC when reading/writing sessions.
- Serialization/deserialization duration and request latency.
- I/O, buffer pool pressure, and replication traffic.
- Cleanup duration when deleting sessions and related attributes.

Store small DTOs instead of large object graphs. If data can be reconstructed from the business database, store only reference keys. Enforce sensible attribute size limits at the application layer and measure real payloads before changing serializers.

Do not read `ATTRIBUTE_BYTES` directly in a SQL console just to inspect contents. The binary column may hold Java serialization or JSON containing personal and security data. For statistics, prefer `COUNT(*)`, total payload sizes, or row counts per session without exporting raw bytes. Access permissions on session tables must be restricted like authentication data.

## 10. Compatibility Across Instances

In a multi-instance environment, all nodes connect to the same session database. Node A may write an attribute; Node B will deserialize that attribute on the next request. Therefore, nodes must agree on:

- The same serializer and conversion rules.
- The same DTO versions or compatible reading across active versions.
- The same custom principal and classes stored in sessions.
- The same timezone, date/time formats, enum mappings, and null handling if using JSON.
- The same Spring Session/JDBC schema configuration.

A class may serialize on Node A yet be missing or incompatible on Node B. Errors often appear behind load balancers when requests shift to another instance. Single-node tests are insufficient to verify cross-read compatibility.

For rolling deployments, consider both reading old data from new nodes and rollback safety. If a new node writes a payload old nodes do not understand, a rollback can break newly created sessions. You can roll out in two phases: first release a version able to read both old and new formats while still writing the old format; once all nodes are upgraded, switch writers to the new format; finally remove old readers after legacy sessions expire.

## 11. Securing Binary Data

Storing data as a `BLOB` does not automatically make it secure. Both Java serialization and JSON can contain sensitive data. Anyone with database read access can extract payloads and attempt to decode them if they know the format or have matching classes.

Measures to consider:

- Restrict read/write access on `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` to the application account and required operations teams.
- Protect database connections with TLS and securely managed credentials.
- Avoid storing unnecessary credentials in sessions; avoid logging raw payloads or debug backups.
- If application-level payload encryption is required, design key management, rotation, and ciphertext versioning before rollout.
- Never deserialize payloads from untrusted sources. With polymorphic JSON, use narrow type IDs/allowlists.
- Account for Java deserialization risks if the database or data could be tampered with by untrusted actors; store only application-controlled object graphs and classes.

Payload encryption adds complexity to key rotation and recovery. If an encryption key is lost, sessions may become unreadable. Test backup/restore and key rotation procedures before enabling it.

## 12. Testing Value Conversion

Tests should cover both conversion directions and persistence through the real repository.

1. **Basic round-trip:** serialize a session DTO and deserialize it; verify values and types are preserved.
2. **Object graph:** verify nested fields, collections, enums, date/time types, and nulls if used by the application.
3. **Unsupported types:** verify converters reject non-allowlisted classes with clear errors.
4. **Corrupted data:** test truncated byte arrays, invalid formats, or unsupported versions; the application must detect failures rather than returning dummy objects.
5. **Backward compatibility:** read fixtures generated by the previous version.
6. **Forward/rollback compatibility:** verify old nodes can handle new data if deployment requirements demand it.
7. **JDBC integration:** write a session through `JdbcIndexedSessionRepository`, read it back from the database, and confirm attributes are restored.
8. **Cross-instance:** write from instance A and read from instance B using the same schema and converters.
9. **SecurityContext:** if sessions store Spring Security context, test real application `Authentication`, authorities, and principal types.
10. **Size:** measure conversion time and byte sizes with payloads near production scale.

For Java serialization, keep byte array fixtures from older class versions to verify `serialVersionUID` and compatibility. For JSON, keep fixtures for each version and test migration functions. Never use real user session data as fixtures; craft synthetic data containing no personal details or credentials.

## 13. Common Operational Errors

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Error calling `getAttribute()` | Deserializer cannot restore payload or class is missing from classpath | Inspect exception type, converter, and class versions; do not dump payload |
| `NotSerializableException` on save | Attribute contains a non-serializable object | Locate the class in the object graph and replace with an appropriate DTO |
| `InvalidClassException` after deployment | `serialVersionUID` or class structure changed | Test legacy fixtures, migration, or session expiration plan |
| JSON fails to restore expected class | Missing type ID, allowlist entry, or converter mapping | Check envelope schema and type ID registry |
| Instance A reads successfully, Instance B fails | Different converters/classpaths across nodes | Synchronize versions and run cross-read tests |
| Attributes table grows rapidly | Large payloads or too many attributes per session | Measure row counts, average size, and trim object graphs |
| New deployment logs out users / fails requests | New format cannot read old payloads | Deploy compatible converter before switching write format |
| SQL console displays unreadable data | `ATTRIBUTE_BYTES` contains binary serialization or JSON-encoded bytes | Do not attempt to read raw payloads in production; use filtered diagnostic tools |

During investigation, record the attribute name if permitted, converter type, exception class, application version, and request correlation ID. Never write byte arrays, session IDs, principals, or entire object graphs to logs.

## 14. Safe Workflow for Changing Serializers

When switching from Java serialization to JSON or changing payload schemas, follow this sequence:

1. Inventory all session attribute types currently stored, including `SecurityContext` if present.
2. Create synthetic fixtures representing existing types and versions.
3. Build converters capable of reading the old format before writing the new format.
4. Test round-trip conversion, corrupted data handling, disallowed types, and cross-instance reads.
5. Deploy a version capable of reading both old and new formats across all nodes.
6. After all nodes support the new format, switch writers to the new format.
7. Monitor deserialization errors and session lookup failures during the transition.
8. Remove the old reader only after the maximum lifetime of old sessions has elapsed or after controlled migration/invalidation.
9. Verify the rollback plan; older versions may not read new payloads unless backward compatibility was designed in.

If compatibility cannot be maintained, schedule a planned session purge via Spring Session APIs or an officially supported procedure. Do not manually run bulk `DELETE` on the attributes table while ignoring metadata relationships and repository logic.

## 15. Principles to Remember

- `SPRING_SESSION_ATTRIBUTES.ATTRIBUTE_BYTES` holds the binary representation of each session attribute; `ATTRIBUTE_NAME` identifies the attribute name.
- Spring Session JDBC uses `ConversionService` to convert `Object` to `byte[]` and restore `byte[]` back to an object.
- Default configuration relies on Java serialization; the object graph must be serializable and classes must remain compatible at deserialization time.
- `serialVersionUID` helps control Java serialization versioning but does not replace data compatibility testing.
- You can supply `springSessionConversionService` for custom converters; both directions and all actual attribute types must be supported.
- JSON still requires schema/type mapping; use stable type IDs and class allowlists, never letting payloads choose arbitrary classes.
- Keep serializers, DTOs, classpaths, and conversion rules consistent across instances.
- Version payloads and deploy compatible readers before switching writers during rolling deployments.
- Keep session attributes small, avoid storing resources or large entities, and never print raw BLOBs or session data into logs.
# Binary Attribute Data and Value Conversion

## Lesson Objectives

Spring Session JDBC stores session information in relational tables. Each session attribute may be a String, number, collection, or application-defined Java object. Databases do not store live Java objects directly, so the repository must convert values into binary form before writing and restore objects when reading back.

This lesson explains the role of the `ATTRIBUTE_BYTES` column, the bidirectional conversion mechanism between objects and byte arrays, the impact of data types and JDBC drivers, as well as how to inspect and handle errors without exposing session contents.

After this lesson, you will be able to:

- Describe the `SPRING_SESSION_ATTRIBUTES` table structure and the meaning of the binary column.
- Distinguish SQL type conversion, JDBC conversion, and Java object serialization.
- Explain how Spring Session JDBC converts attributes into bytes and restores values.
- Recognize the limits of Java serialization and object graph compatibility requirements.
- Choose suitable DTOs to store in a session.
- Understand when customizing the attribute conversion mechanism is necessary.
- Inspect binary data sizes and status without reading or exposing session secrets.
- Test round-trip conversion, version compatibility, and deserialization errors.

## 1. Why Are Session Attributes Stored in Binary Form?

A session can contain many data types:

~~~java
session.setAttribute("locale", "vi");
session.setAttribute("cartCount", 3);
session.setAttribute("cartSnapshot", cartSnapshot);
~~~

A relational database stores data in columns with SQL types such as `VARCHAR`, `INTEGER`, `TIMESTAMP`, `BLOB`, or equivalent binary types. It cannot store a Java object living on the JVM heap as an object directly usable after an application restart.

Spring Session JDBC must perform two steps:

1. Convert the Java attribute value into a byte array to write into the binary column.
2. Read the byte array from the JDBC result set and convert it back into a Java object when loading the session.

Data flow:

~~~text
Java Object in HttpSession
          |
          | serialization / conversion
          v
       byte[]
          |
          | JDBC parameter binding
          v
SPRING_SESSION_ATTRIBUTES.ATTRIBUTE_BYTES
          |
          | JDBC result retrieval
          v
       byte[]
          |
          | deserialization / conversion
          v
Restored Java Object
~~~

As a result, sessions can be stored in a shared database and restored by another Spring instance. The reading instance must be able to understand the byte format produced by the writing instance.

Serialization is a data representation conversion. It does not inherently encrypt secrets, compress data, or verify content integrity.

## 2. Attributes Table Structure in Spring Session JDBC

Spring Session JDBC's default schema typically splits session information and attributes into two tables:

- `SPRING_SESSION` stores identifiers, creation time, last access time, inactivity timeout, and index metadata if used.
- `SPRING_SESSION_ATTRIBUTES` stores each session attribute as a row containing the attribute name and binary data.

Illustrative PostgreSQL schema example:

~~~sql
CREATE TABLE SPRING_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BYTEA NOT NULL,
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES SPRING_SESSION(PRIMARY_ID)
        ON DELETE CASCADE
);
~~~

This example uses PostgreSQL data types. Spring Session schema scripts may use different binary types depending on the database engine:

| Database | Common binary type |
|---|---|
| PostgreSQL | `BYTEA` |
| MySQL or MariaDB | `BLOB` or BLOB variants |
| SQL Server | `VARBINARY(MAX)` |
| Oracle | `BLOB` |

Use the schema script intended for your exact database and Spring Session version. Never replace the binary column with `VARCHAR` or `TEXT` simply to read contents via SQL.

### Column Meanings

| Column | Role |
|---|---|
| `SESSION_PRIMARY_ID` | References the internal primary key of the session row in `SPRING_SESSION` |
| `ATTRIBUTE_NAME` | Attribute name set in `HttpSession` |
| `ATTRIBUTE_BYTES` | Serialized bytes of the attribute value |

The composite primary key of `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME` allows one session to hold many attributes, each with its own row. The foreign key links attribute rows to the session row. With schemas defining `ON DELETE CASCADE`, deleting the session row also deletes related attribute rows.

Distinguish `PRIMARY_ID` from `SESSION_ID` in the session table. `PRIMARY_ID` is the internal key used for database relationships; `SESSION_ID` is the session identifier Spring Session uses to look up the session from requests. Do not expose these values in administrative UIs or unprotected logs.

Table names, columns, and data types can change when applications customize schemas or upgrade versions. Always check the active schema script instead of assuming every system matches the example structure.

## 3. Three Conversion Layers to Distinguish

When an attribute is stored in JDBC, three distinct conversion layers are involved:

1. **Object serialization**: converts a Java object into a byte array and vice versa.
2. **JDBC binding and retrieval**: passes the byte array into a `PreparedStatement` and retrieves binary data from a `ResultSet` or `BLOB`.
3. **SQL type mapping**: maps the database engine's column type to a type supported by the JDBC driver.

For example, a `CartSnapshot` object is serialized into `byte[]`. The repository sends the byte array to a `BYTEA` or `BLOB` column. On read, the driver returns binary data to the repository, after which the deserialization mechanism restores `CartSnapshot`.

The JDBC driver does not know how to reconstruct business objects from a byte array on its own. Conversely, the serializer is not responsible for opening connections or executing SQL statements.

### SQL Type Conversion Is Not Serialization

If the column is `BLOB`, the JDBC driver may represent data via `Blob` or a byte array depending on how the repository accesses it. If the column is `BYTEA`, the PostgreSQL driver normally maps data to a byte array.

Those conversions only handle transferring binary data. Restoring the Java object remains the responsibility of Spring Session's serializer or conversion mechanism.

Therefore, casting columns with SQL `CAST` cannot replace deserialization. The byte array of a Java object is not necessarily UTF-8 text, JSON, or a human-readable string.

## 4. How Does Spring Session JDBC Convert Attributes?

The JDBC repository needs a bidirectional conversion mechanism:

- Any application-supported attribute value to `byte[]`.
- `byte[]` back to the corresponding Java object when loading attributes.

In common Spring Session JDBC configurations, the default mechanism relies on Java serialization through Spring converters such as `SerializingConverter` and `DeserializingConverter`. Exact configuration and extension points may vary by library version.

Write flow:

1. A controller or service calls `session.setAttribute(name, value)`.
2. Spring Session marks the attribute to be saved per `SaveMode`.
3. The repository converts the object to a byte array using the conversion/serialization mechanism.
4. JDBC writes the byte array into `ATTRIBUTE_BYTES`.
5. The repository transaction completes per configuration.

Read flow:

1. A request sends a valid Session ID.
2. The repository locates the matching session row.
3. The repository reads the attribute rows.
4. The JDBC driver returns binary data.
5. The conversion/serialization mechanism deserializes bytes into objects.
6. The application accesses the value via `session.getAttribute(name)`.

Do not write custom SQL to decode session data manually on the request path. Let the Spring Session repository handle reading and restoring attributes.

### Example with Spring Converters

The snippet below illustrates a standalone Java serialization converter pair:

~~~java
import org.springframework.core.convert.converter.Converter;
import org.springframework.core.serializer.support.DeserializingConverter;
import org.springframework.core.serializer.support.SerializingConverter;

public class AttributeSerializationExample {

    private final Converter<Object, byte[]> serializer =
            new SerializingConverter();

    private final Converter<byte[], Object> deserializer =
            new DeserializingConverter();

    public byte[] encode(Object value) {
        return serializer.convert(value);
    }

    public Object decode(byte[] bytes) {
        return deserializer.convert(bytes);
    }
}
~~~

This example illustrates both conversion directions clearly. It is not a complete repository configuration and should not be used to write directly to Spring Session tables. When changing the conversion mechanism, use the extension point documented for your exact Spring Session JDBC version.

## 5. Java Serialization and Object Graph Requirements

Java serialization can turn an object into a byte stream if the class and referenced objects satisfy serialization rules.

Small DTO example:

~~~java
import java.io.Serializable;
import java.util.List;

public record CartLine(String productId, int quantity)
        implements Serializable {
}

public record CartSnapshot(List<CartLine> lines)
        implements Serializable {
}
~~~

Application saving the snapshot:

~~~java
HttpSession session = request.getSession();
session.setAttribute(
        "cartSnapshot",
        new CartSnapshot(List.of(new CartLine("BOOK-01", 2)))
);
~~~

This example uses Java records, requiring Java 16 or later. On older Java versions, use regular classes implementing `Serializable`.

### The Entire Object Graph Must Be Compatible

If `CartSnapshot` holds a `List<CartLine>`, the elements in the list must also meet the serializer's requirements. A parent object declaring `implements Serializable` does not automatically make every child object serializable.

Common pitfalls:

- A field references an object that does not support serialization.
- A collection contains an unserializable element.
- An object retains references to sockets, streams, threads, or connections.
- An ORM entity has proxies or lazy relationships that cannot be restored after the request ends.
- A class changes across versions so old data fails to deserialize.

Prefer small DTOs containing only data needed for subsequent requests. If fresh business data is needed, store an ID and query the business database again.

### serialVersionUID

For traditional Java-serialized classes, `serialVersionUID` helps verify class compatibility when deserializing previously written data.

Example:

~~~java
import java.io.Serializable;

public class CartSnapshot implements Serializable {

    private static final long serialVersionUID = 1L;

    private String cartId;
    private int itemCount;

    public CartSnapshot() {
    }

    public CartSnapshot(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Declaring an explicit `serialVersionUID` prevents accidental UID changes caused by structural edits. However, keeping the UID unchanged does not guarantee every field modification is business-compatible. Test with legacy data and verify initialization rules for new fields.

## 6. Value Conversion and ConversionService

Spring provides `ConversionService` to convert between Java types. In the context of saving session attributes, distinguish:

- Application type conversion, such as String to `LocalDate`.
- Serialization, such as a DTO to a byte array.
- Deserialization, such as a byte array to a DTO.

These operations are related, but not identical.

Spring Session JDBC has an attribute conversion mechanism to turn objects into bytes and restore objects. Some versions allow customizing the conversion service or converters through repository configuration APIs. Check the official extension point of your project's version before writing configuration.

If customized, both directions must be present:

| Direction | Input | Output |
|---|---|---|
| Write | Attribute object | byte array |
| Read | byte array | Attribute object |

Supplying only a write converter without a read converter creates data that can be saved but never restored. Conversely, a read converter incompatible with the written format causes errors when loading sessions.

### Custom Conversion Strategy Example

Suppose an application wants to use JSON for a specific DTO. You can design converters along these lines:

~~~text
CartSnapshot
     |
     | JSON encoder
     v
UTF-8 byte[]
     |
     | JDBC binary column
     v
ATTRIBUTE_BYTES

ATTRIBUTE_BYTES
     |
     | JSON decoder
     v
CartSnapshot
~~~

Converters must clearly specify DTO types, schema versions, missing-field handling, and invalid-data handling. Do not use a generic JSON decoder capable of instantiating arbitrary classes from uncontrolled type metadata.

If the repository in your version does not expose a matching extension point, do not edit tables directly or alter bytes in SQL. Pick a supported configuration option or store data in a separate model outside the session.

## 7. Binary Data Is Not SQL-Readable Text

The `ATTRIBUTE_BYTES` column may hold Java serialization bytes or another binary format. Opening this column in a database client may show garbled characters, escaped bytes, or very long data.

Do not:

- Use `CAST(ATTRIBUTE_BYTES AS VARCHAR)` to guess object contents.
- Use `CONVERT` or change encodings arbitrarily to read bytes.
- Export the entire binary column to CSV or logs.
- Run `SELECT *` on the attributes table in administrative tools.
- Copy production session data to unprotected environments.

Session data can contain login state, user details, internal tokens, or workflow data. Being stored in binary form does not make the data harmless.

### Observing Sizes Without Reading Contents

In PostgreSQL, you can check attribute names and byte sizes using `OCTET_LENGTH` without retrieving binary contents:

~~~sql
SELECT
    ATTRIBUTE_NAME,
    OCTET_LENGTH(ATTRIBUTE_BYTES) AS SIZE_BYTES
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = :primaryId
ORDER BY ATTRIBUTE_NAME;
~~~

This is a PostgreSQL example. Other databases provide equivalent binary size functions, such as `DATALENGTH` in SQL Server or `OCTET_LENGTH` in several other systems.

Even attribute names and sizes can reveal details about application structure. Run queries only in operational tools with appropriate permissions, avoid placing results in public reports, and never return this data to end users.

### Aggregate Statistics

To monitor storage capacity, prefer aggregate statistics over inspecting individual attributes:

- Row count in the attributes table.
- Total bytes of attribute data.
- Average size and percentiles by group.
- Number of expired sessions awaiting cleanup.
- Storage growth rate over time.

Size measurements must use database-appropriate functions. Avoid running continuous full table scans on large tables just to refresh dashboards; consider scheduled sampling, database statistics, or application-level metrics.

## 8. Column Types and JDBC Drivers

Exact binary types depend on the database. Spring Session schema scripts supply appropriate column types for each supported platform.

Examples:

| Database | Binary column | Notes |
|---|---|---|
| PostgreSQL | BYTEA | JDBC normally handles it as a byte array |
| MySQL | BLOB | Different size limits across BLOB, MEDIUMBLOB, and LONGBLOB |
| SQL Server | VARBINARY(MAX) | Suitable for large binary data, though application-level size limits are still needed |
| Oracle | BLOB | May be accessed via JDBC Blob or byte array depending on driver and binding |

Do not automatically pick the largest column type just to avoid errors. Session attributes should stay small; large payloads increase database size, write latency, backups, and network traffic.

### Size Limits

Each database engine and driver imposes its own limits on LOBs, packets, parameters, and memory. A session holding overly large objects can cause:

- Slow requests during serialization and writes.
- Longer transaction or connection hold times.
- Larger database storage and transaction logs.
- Higher backup, replication, and restore costs.
- Slower session reads on subsequent requests.

If you need to store files, images, or large data, store them in object storage or an appropriate data system and keep only reference IDs in the session.

## 9. Updating Attributes and Writing New Bytes

When a session attribute changes, the repository must convert the new value to bytes and update the corresponding row in the attributes table.

Example:

~~~java
CartSnapshot updated =
        new CartSnapshot(List.of(new CartLine("BOOK-02", 1)));

session.setAttribute("cartSnapshot", updated);
~~~

With mutable objects, modifying only a field or nested collection may not be detected by change tracking as expected. Create a new value or call `setAttribute` again after mutating.

Spring Session provides attribute save policies and flush timing modes. Details depend on version and configuration:

- `SaveMode` determines which attributes must be written when the session is saved.
- `FlushMode` determines whether changes are written immediately or batched until save time.

Do not treat writing new bytes as a business transaction for all application data. If concurrent requests update the same session, two requests can still read the old snapshot and overwrite each other's changes.

For data where lost updates cannot be tolerated, store business state in dedicated tables with transactions, versioning, or appropriate atomic update mechanisms. Sessions should hold only small request-serving context.

## 10. Class Changes and Compatibility During Rolling Deployments

Binary data can outlive a single application release. When running multiple instances or upgrading an application, a newer version may read data written by an older version.

Example:

1. App A writes `CartSnapshot` using the old class structure.
2. A new version is deployed to App B.
3. The next request hits App B.
4. App B deserializes the old bytes using the new class.
5. If schemas are incompatible, the request may fail or restore data with missing fields.

### Risky Changes

- Renaming a package or class.
- Renaming a field or changing a field's type.
- Deleting a class currently stored in sessions.
- Changing `serialVersionUID`.
- Changing serializers or converters.
- Changing collection structures or nested types.
- Upgrading Java or libraries in ways that alter deserialization behavior.

### Transition Strategies

| Strategy | Implementation | Impact |
|---|---|---|
| Maintain backward compatibility | New version can read bytes written by old version | Requires testing legacy fixtures |
| Version DTOs | Store version and transform to new model on read | Adds migration logic |
| Controlled conversion | Read and rewrite sessions in the new schema | Requires error handling and handling active sessions |
| Wait for session expiration | Keep old format until TTL naturally expires sessions | Users may have to log in again |
| Coordinated cutover | Drain old writers and switch to the new format | May require a maintenance window |

Do not swap converters and assume all existing rows convert automatically. Databases only store bytes; they do not understand Java classes or object schemas.

If preserving user experience is required, create fixtures from old-version data in a test environment and verify the new version can read them. Never use real production data containing secrets as fixtures.

## 11. Security When Storing and Converting Binary Data

Binary data can hold sensitive information such as personal details, authentication state, or internal tokens. Protect it during storage, transit, and operations.

Principles:

- Use a least-privilege database account.
- Do not grant session table read access to unnecessary users or services.
- Use TLS for application-to-database connections where required by the environment.
- Enable encryption at rest per infrastructure policy.
- Never log byte arrays, session attributes, or Session IDs.
- Restrict access to SQL tools and audit administrative operations.
- Never deserialize data written into the database by untrusted sources.
- Keep libraries and converters up to date.
- Never treat Java serialization as an encryption or integrity verification mechanism.

Java deserialization can be dangerous if input data is controlled by an untrusted actor. Restrict database write permissions, control the classpath, and store only application-managed DTOs. If using a serializer with polymorphic typing, restrict allowed types.

### Application-Layer Encryption

If business requirements mandate encrypting attributes before storage, design an encryption scheme with key management, rotation, and versioning. Do not simply encrypt all bytes using a hardcoded key in source code.

An encryption design must specify:

- Approved algorithms and modes.
- Key source and lifecycle.
- Nonce/IV and authentication tag.
- Ciphertext format version.
- How key rotation works while older sessions remain active.
- Error handling when decryption fails.

This is a separate protection layer, not a default responsibility of the BLOB column or serializer.

## 12. Schema and Migration Configuration

Spring Session JDBC requires the session and attributes tables along with their corresponding indexes and constraints. In development, Spring Boot can initialize the schema with configuration such as:

~~~properties
spring.session.jdbc.initialize-schema=always
~~~

In production, manage schemas with a migration tool such as Flyway or Liquibase following your organization's process. Use the schema script matching your database engine and Spring Session version.

Do not:

- Change `ATTRIBUTE_BYTES` to a text type to view data.
- Drop foreign keys or primary keys for speed without evaluating impact.
- Rename internal columns without configuring the repository accordingly.
- Run schema initialization that destroys active session data.
- Upgrade Spring Session without checking for schema changes.

When modifying schemas, test on a database copy or staging environment with representative data. Ensure old and new application versions can coexist during rollout if your deployment strategy requires it.

## 13. Testing Value Conversion

Test both serializers/converters and real JDBC repository flows.

### Round-Trip Unit Tests

Round-trip tests verify that an object retains expected data after serialization and deserialization.

Example with Java serialization converters:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.serializer.support.DeserializingConverter;
import org.springframework.core.serializer.support.SerializingConverter;

class SessionAttributeConversionTest {

    private final SerializingConverter serializer =
            new SerializingConverter();

    private final DeserializingConverter deserializer =
            new DeserializingConverter();

    @Test
    void shouldRestoreSessionAttribute() {
        CartSnapshot original = new CartSnapshot(
                List.of(new CartLine("BOOK-01", 2))
        );

        byte[] bytes = serializer.convert(original);
        Object restored = deserializer.convert(bytes);

        assertThat(restored).isInstanceOf(CartSnapshot.class);

        CartSnapshot actual = (CartSnapshot) restored;
        assertThat(actual.lines()).hasSize(1);
        assertThat(actual.lines().get(0).productId()).isEqualTo("BOOK-01");
        assertThat(actual.lines().get(0).quantity()).isEqualTo(2);
    }

    record CartLine(String productId, int quantity)
            implements java.io.Serializable {
    }

    record CartSnapshot(List<CartLine> lines)
            implements java.io.Serializable {
    }
}
~~~

This test illustrates the converters. Production tests must use the actual converters and repository configuration. If the application uses a custom conversion service, test the exact write/read converter pair.

### Integration Tests with the JDBC Repository

An integration test should:

1. Start a test database matching the target engine.
2. Initialize the Spring Session JDBC schema.
3. Start the application context with the JDBC repository.
4. Send a request creating a session and saving a DTO.
5. Capture the cookie or Session ID from the response.
6. Send a new request to reload the session.
7. Verify the attribute is restored with the expected type and value.
8. Update the attribute and verify the new data is saved.
9. Invalidate the session and verify session and attribute rows are handled per schema.
10. Repeat the test using data written by an older DTO version if rolling deployments are supported.

Mocking `HttpSession` does not test binary data, JDBC binding, transactions, or serialization. Integration tests with a real repository are necessary.

### H2 vs. Production Databases

H2 is useful for fast tests, yet does not fully mirror `BLOB`, `BYTEA`, LOB handling, transactions, and driver limits of every production database.

If production uses PostgreSQL, MySQL, SQL Server, or Oracle, run additional integration tests against the real engine using Testcontainers or an equivalent test environment. This uncovers differences in binary types and JDBC drivers.

## 14. Diagnosing Binary Data Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Error saving attribute | Object graph is not serializable | Inspect class and nested fields |
| Error reading session | Bytes incompatible with current converter | Verify serializer, class versions, and legacy data |
| `ClassNotFoundException` | Serialized class is no longer on the classpath | Check renamed or removed packages/classes |
| `InvalidClassException` | Incompatible `serialVersionUID` or class structure | Check UID and legacy data fixtures |
| SQL error writing BLOB | Incompatible column type, size limit, or driver | Check database-specific schema and JDBC driver |
| Error reading BLOB | Binary retrieval method incompatible with driver | Check repository and driver version |
| Slow request when saving session | Large object or too many serialized attributes | Measure sizes and reduce session payload |
| App A reads successfully, App B fails | Converters or DTOs incompatible across instances | Compare configuration and classes across instances |

When investigating, pinpoint whether the failure occurs during serialization, JDBC write, JDBC read, or deserialization. Never dump actual byte arrays to logs to inspect contents.

You may log safe diagnostic metadata such as converter name, exception class, masked attribute name, or a non-sensitive correlation ID. Limit logging attribute names if those names reveal business information.

## 15. Common Misconceptions

**"ATTRIBUTE_BYTES is JSON so it can be read directly."**  
No. This column holds bytes produced by the active converter. When using Java serialization, the data is neither JSON nor UTF-8 text.

**"The JDBC driver restores Java objects automatically."**  
The driver only supplies binary data according to JDBC types. Spring Session's conversion mechanism restores the objects.

**"Changing the column type to TEXT makes debugging easier."**  
That change breaks the binary schema contract and can prevent the repository from writing or reading data.

**"The RedisSerializer bean also controls JDBC sessions."**  
No. The `springSessionDefaultRedisSerializer` bean configures Spring Session Redis. The JDBC repository has its own attribute conversion mechanism.

**"Only the parent object needs Serializable."**  
Objects referenced inside the serialized graph must also satisfy serializer requirements.

**"Keeping serialVersionUID makes every change compatible."**  
A stable UID does not guarantee that new field meanings or structures remain compatible with old data.

**"Deleting attribute rows with SQL fixes session errors."**  
Doing so can leave sessions alive without attributes or drop business state. Use repository APIs and controlled administrative procedures.

**"Passing H2 tests means production BLOBs definitely work."**  
Column types, drivers, and LOB behavior vary across databases. Test against the production database engine.

## 16. Self-Check

1. Why does Spring Session JDBC store attributes in a binary column?
2. What is the role of `SPRING_SESSION_ATTRIBUTES`?
3. Which column of the session table does `SESSION_PRIMARY_ID` link to?
4. How does serialization differ from JDBC type mapping?
5. Why cannot `ATTRIBUTE_BYTES` data be read as UTF-8 or JSON by default?
6. What does Java serialization require from an object graph?
7. What does `serialVersionUID` help with, and what does it not guarantee?
8. Why are converters needed for both the write and read directions?
9. Why should JPA entities, sockets, or `HttpServletRequest` not be stored in sessions?
10. Why do converter changes need a compatibility plan during rolling deployments?
11. How can attribute sizes be inspected without reading binary contents?
12. Why are integration tests with a production-equivalent database more important than using mocks alone?

### Suggested Answers

1. Because attributes can be Java objects; the repository must convert them into bytes to store them in a database.
2. The table stores each attribute per session, with the attribute name and binary data.
3. `SESSION_PRIMARY_ID` references `SPRING_SESSION.PRIMARY_ID`.
4. Serialization converts Java objects to bytes and back; JDBC type mapping handles how the driver transfers SQL types such as `BLOB` or `BYTEA`.
5. Because the bytes may be Java serialization or another binary format, not plain text.
6. Referenced objects in the graph must be compatible with the serializer being used.
7. A UID helps control class version identification in Java serialization, but does not guarantee every field change is business-compatible.
8. Without a read converter, data can be written but never restored; without a write converter, bytes cannot be produced in the expected format.
9. Those objects are tied to request, connection, or persistence lifecycles and are unsuitable for serialization/sharing.
10. New instances may fail to read bytes written by old instances.
11. Use the database's binary length function, such as `OCTET_LENGTH` in PostgreSQL, without selecting byte contents.
12. Mocks do not faithfully simulate schema, driver, LOB binding, transactions, and serialization of the real repository.

## Conclusion

Spring Session JDBC stores each session attribute in `SPRING_SESSION_ATTRIBUTES`, with the attribute name and converted bytes residing in `ATTRIBUTE_NAME` and `ATTRIBUTE_BYTES`. The repository converts Java objects into byte arrays on write, then uses the conversion/deserialization mechanism to restore objects when loading the session. The binary column type depends on the database engine, such as `BYTEA`, `BLOB`, `VARBINARY`, or Oracle `BLOB`.

Distinguish serialization from JDBC type mapping, use small and stable DTOs, control the entire object graph, and test legacy data when changing classes or converters. Never read, log, or expose session attribute bytes in operational tools; inspect only metadata and sizes when needed. For format changes, plan compatibility or migrations so instances in rolling deployments can continue reading data written by one another.
